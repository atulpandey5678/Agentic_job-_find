"""
email_settings router — Gmail SMTP config, template, attachments, send + apply tracking + reply checking.

Endpoints:
  GET  /email-settings/{user_id}              — get current settings (password masked)
  POST /email-settings/{user_id}              — save Gmail + template
  POST /email-settings/{user_id}/test         — test SMTP connection
  GET  /email-settings/{user_id}/attachments  — list attachments (no content)
  POST /email-settings/{user_id}/attachments  — upload attachment (base64)
  DELETE /email-settings/{user_id}/attachments/{att_id} — remove attachment
  POST /email-settings/{user_id}/send/{job_id} — send application email
  GET  /email-settings/{user_id}/applications  — list sent applications
  POST /email-settings/{user_id}/check-replies — check Gmail IMAP for HR replies
"""
import logging
import base64
import time
from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from pydantic import BaseModel
from typing import Optional
from app.repositories.email_settings_repo import (
    get_email_settings, save_email_settings,
    save_attachment, get_attachments, delete_attachment,
    get_all_attachments_with_content,
    record_application, get_applications_for_user, has_applied,
    update_application_reply,
    has_emailed_address, get_all_contacted_emails,
)
from app.repositories.match_repo import get_contact_for_job
from app.repositories.job_repo import get_job_with_requirements
from app.services.email_service import send_email, test_smtp_connection
from app.services.imap_service import check_replies_imap

router = APIRouter(prefix="/email-settings", tags=["Email Settings"])
logger = logging.getLogger(__name__)

# ─── In-memory rate limiter for reply checks ───────────────────────────────────
_last_reply_check: dict = {}  # user_id -> timestamp (seconds)
REPLY_CHECK_INTERVAL = 300  # 5 minutes


# ─── Request / Response models ─────────────────────────────────────────────────

class EmailSettingsRequest(BaseModel):
    gmail_address: str
    app_password: str          # 16-char Gmail App Password
    your_name: str = ""
    subject_template: str = "Application for {{job_title}} at {{company}}"
    body_template: str = (
        "Dear Hiring Team,\n\n"
        "I am writing to express my interest in the {{job_title}} position at {{company}}.\n\n"
        "Please find my resume attached. I look forward to hearing from you.\n\n"
        "Best regards,\n{{your_name}}"
    )


class BulkSendItem(BaseModel):
    company: str
    email: str
    job_title: str = ""


class BulkSendRequest(BaseModel):
    recipients: list[BulkSendItem]


class SendEmailRequest(BaseModel):
    user_id: str


# ─── Helpers ───────────────────────────────────────────────────────────────────

def _fill_template(template: str, job: dict, your_name: str) -> str:
    return (
        template
        .replace("{{company}}", job.get("company_name") or "")
        .replace("{{job_title}}", job.get("job_title") or "")
        .replace("{{location}}", job.get("location") or "")
        .replace("{{your_name}}", your_name)
    )


def _mask_password(pw: str) -> str:
    if not pw:
        return ""
    return pw[:4] + "••••••••••••"


# ─── Routes ────────────────────────────────────────────────────────────────────

@router.get("/{user_id}")
async def get_settings(user_id: str):
    settings = await get_email_settings(user_id)
    if not settings:
        return {"success": True, "data": None}
    # Never return full password to frontend
    safe = {**settings}
    safe["app_password"] = _mask_password(settings.get("app_password", ""))
    return {"success": True, "data": safe}


@router.post("/{user_id}")
async def upsert_settings(user_id: str, body: EmailSettingsRequest):
    gmail = body.gmail_address.strip().lower()
    if "@gmail.com" not in gmail:
        raise HTTPException(400, "Must be a Gmail address (@gmail.com)")
    # Strip non-ASCII chars from app password (copy-paste often adds invisible Unicode)
    pw = body.app_password.strip().replace(" ", "")
    pw = pw.encode("ascii", errors="ignore").decode("ascii")
    if len(pw) < 16:
        raise HTTPException(400, "App Password must be 16 characters (no spaces). If you copy-pasted it, try typing it manually.")

    saved = await save_email_settings(user_id, {
        "gmail_address": gmail,
        "app_password": pw,
        "your_name": body.your_name.strip(),
        "subject_template": body.subject_template,
        "body_template": body.body_template,
    })
    safe = {**saved}
    safe["app_password"] = _mask_password(pw)
    return {"success": True, "data": safe, "message": "Settings saved"}


@router.post("/{user_id}/test")
async def test_connection(user_id: str):
    """Verify Gmail credentials without sending an email."""
    settings = await get_email_settings(user_id)
    if not settings:
        raise HTTPException(400, "No email settings found. Save your Gmail settings first.")
    result = test_smtp_connection(settings["gmail_address"], settings["app_password"])
    if result["success"]:
        return {"success": True, "message": f"Connected! Ready to send from {result['email']}"}
    raise HTTPException(400, result["error"])


@router.get("/{user_id}/attachments")
async def list_attachments(user_id: str):
    atts = await get_attachments(user_id)
    return {"success": True, "data": atts}


@router.post("/{user_id}/attachments")
async def upload_attachment(
    user_id: str,
    file: UploadFile = File(...),
):
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:  # 10 MB limit
        raise HTTPException(400, "File too large. Max 10 MB.")
    content_b64 = base64.b64encode(content).decode("utf-8")
    mime_type = file.content_type or "application/octet-stream"
    att = await save_attachment(user_id, file.filename or "attachment", content_b64, mime_type)
    # Don't return content in response
    return {"success": True, "data": {"id": att["id"], "filename": att["filename"], "mime_type": att["mime_type"]}}


@router.delete("/{user_id}/attachments/{attachment_id}")
async def remove_attachment(user_id: str, attachment_id: str):
    await delete_attachment(attachment_id, user_id)
    return {"success": True, "message": "Attachment removed"}


@router.post("/{user_id}/send/{job_id}")
async def send_application(user_id: str, job_id: str):
    """
    Send application email for a specific job.
    - Loads Gmail settings + template from DB
    - Loads HR email from contacts table
    - Fills template with job data
    - Loads all user attachments
    - Sends via Gmail SMTP
    - Records in applications table
    """
    # 1. Check already applied
    if await has_applied(user_id, job_id):
        raise HTTPException(409, "You already applied to this job.")

    # 2. Load settings
    settings = await get_email_settings(user_id)
    if not settings or not settings.get("gmail_address") or not settings.get("app_password"):
        raise HTTPException(400, "Email not configured. Go to Email Settings and add your Gmail + App Password.")

    # 3. Load HR email
    contact = await get_contact_for_job(job_id)
    if not contact or not contact.get("email"):
        raise HTTPException(404, "No HR email found for this company. Click 'Find HR Emails' on the dashboard first.")

    hr_email = contact["email"]

    # 3b. Check if already emailed this address (from any previous search/job)
    if await has_emailed_address(user_id, hr_email):
        raise HTTPException(409, f"You already contacted {hr_email} from a previous search. Same HR, different job listing.")

    # 4. Load job details
    job = await get_job_with_requirements(job_id)
    if not job:
        raise HTTPException(404, "Job not found.")

    # 5. Fill template
    your_name = settings.get("your_name") or settings["gmail_address"].split("@")[0]
    subject = _fill_template(settings.get("subject_template", ""), job, your_name)
    body = _fill_template(settings.get("body_template", ""), job, your_name)

    # 6. Load attachments
    attachments = await get_all_attachments_with_content(user_id)
    att_list = [
        {
            "filename": a["filename"],
            "content_b64": a["content_b64"],
            "mime_type": a["mime_type"],
        }
        for a in attachments
    ]

    # 7. Send
    result = send_email(
        from_email=settings["gmail_address"],
        app_password=settings["app_password"],
        to_email=hr_email,
        subject=subject,
        body=body,
        attachments=att_list if att_list else None,
    )

    if not result["success"]:
        raise HTTPException(500, result["error"])

    # 8. Record application
    await record_application(user_id, job_id, hr_email, subject)

    return {
        "success": True,
        "message": f"Email sent to {hr_email}",
        "data": {"to": hr_email, "subject": subject},
    }


@router.get("/{user_id}/applications")
async def list_applications(user_id: str):
    apps = await get_applications_for_user(user_id)
    return {"success": True, "data": apps}


@router.get("/{user_id}/contacted-emails")
async def get_contacted_emails(user_id: str):
    """Get all email addresses this user has ever contacted (for frontend dedup)."""
    emails = await get_all_contacted_emails(user_id)
    return {"success": True, "data": emails}


@router.post("/{user_id}/check-replies")
async def check_replies(user_id: str):
    """
    Check Gmail IMAP for replies from HR contacts.
    - Rate limited: 5 min between checks per user
    - Matches replies to applications by sender address
    - Updates application records with reply metadata
    """
    # 1. Rate limiting
    now = time.time()
    last_check = _last_reply_check.get(user_id, 0)
    elapsed = now - last_check
    if elapsed < REPLY_CHECK_INTERVAL:
        seconds_remaining = int(REPLY_CHECK_INTERVAL - elapsed)
        raise HTTPException(
            429,
            detail=f"Please wait {seconds_remaining} seconds before checking again.",
        )

    # 2. Get email settings
    settings = await get_email_settings(user_id)
    if not settings or not settings.get("gmail_address") or not settings.get("app_password"):
        raise HTTPException(400, "Email not configured. Go to Email Settings and add your Gmail + App Password.")

    # 3. Get all applications for user
    applications = await get_applications_for_user(user_id)
    if not applications:
        _last_reply_check[user_id] = now
        return {"success": True, "data": {"new_replies": [], "count": 0}}

    # 4. Filter out applications that already have reply_status = "replied"
    pending_apps = [a for a in applications if a.get("reply_status") != "replied"]
    if not pending_apps:
        _last_reply_check[user_id] = now
        return {"success": True, "data": {"new_replies": [], "count": 0}}

    # 5. Collect unique HR emails from pending applications
    hr_emails = list(set(a["to_email"] for a in pending_apps if a.get("to_email")))
    if not hr_emails:
        _last_reply_check[user_id] = now
        return {"success": True, "data": {"new_replies": [], "count": 0}}

    # 6. Call IMAP service
    result = check_replies_imap(
        gmail_address=settings["gmail_address"],
        app_password=settings["app_password"],
        hr_emails=hr_emails,
    )

    if not result["success"]:
        error_type = result.get("error_type", "transient")
        error_msg = result.get("error", "Unknown error")
        logger.error("IMAP check failed for user %s: [%s] %s", user_id, error_type, error_msg)

        if error_type == "auth":
            raise HTTPException(401, error_msg)
        else:
            # timeout or transient
            raise HTTPException(503, error_msg)

    # 7. Update rate limiter
    _last_reply_check[user_id] = now

    # 8. Match replies to applications by sender address
    replies = result.get("replies", [])
    if not replies:
        return {"success": True, "data": {"new_replies": [], "count": 0}}

    # Build lookup: hr_email -> list of pending application records
    email_to_apps: dict = {}
    for app in pending_apps:
        to_email = (app.get("to_email") or "").strip().lower()
        if to_email:
            email_to_apps.setdefault(to_email, []).append(app)

    new_reply_ids = []
    for reply in replies:
        sender = (reply.get("from") or "").strip().lower()
        matching_apps = email_to_apps.get(sender, [])
        for app in matching_apps:
            try:
                await update_application_reply(
                    application_id=app["id"],
                    reply_status="replied",
                    replied_at=reply.get("date", ""),
                    reply_subject=reply.get("subject", ""),
                    reply_snippet=(reply.get("snippet", ""))[:200],
                )
                new_reply_ids.append(app["job_id"])
            except Exception as e:
                logger.error("Failed to update reply for app %s: %s", app.get("id"), str(e))

        # Remove matched apps so we don't double-update
        if sender in email_to_apps:
            del email_to_apps[sender]

    return {
        "success": True,
        "data": {
            "new_replies": new_reply_ids,
            "count": len(new_reply_ids),
        },
    }


@router.post("/{user_id}/send-bulk")
async def send_bulk(user_id: str, body: BulkSendRequest):
    """
    Send personalized emails to a list of company/email pairs.
    - Uses the user's configured template
    - Skips emails already sent to (global dedup)
    - Returns results per recipient
    """
    import asyncio

    # 1. Load settings
    settings = await get_email_settings(user_id)
    if not settings or not settings.get("gmail_address") or not settings.get("app_password"):
        raise HTTPException(400, "Email not configured. Go to Email Settings first.")

    # 2. Load attachments
    attachments = await get_all_attachments_with_content(user_id)
    att_list = [
        {"filename": a["filename"], "content_b64": a["content_b64"], "mime_type": a["mime_type"]}
        for a in attachments
    ]

    # 3. Get already-contacted emails for dedup
    contacted = await get_all_contacted_emails(user_id)
    contacted_set = set(e.lower() for e in contacted)

    your_name = settings.get("your_name") or settings["gmail_address"].split("@")[0]
    results = []

    for item in body.recipients:
        email_lower = item.email.strip().lower()

        # Skip if already contacted
        if email_lower in contacted_set:
            results.append({"company": item.company, "email": item.email, "status": "skipped", "reason": "Already contacted"})
            continue

        # Fill template
        job_data = {"company_name": item.company, "job_title": item.job_title or "Open Position", "location": ""}
        subject = _fill_template(settings.get("subject_template", "Application for {{job_title}} at {{company}}"), job_data, your_name)
        body_text = _fill_template(settings.get("body_template", ""), job_data, your_name)

        # Send
        result = send_email(
            from_email=settings["gmail_address"],
            app_password=settings["app_password"],
            to_email=item.email.strip(),
            subject=subject,
            body=body_text,
            attachments=att_list if att_list else None,
        )

        if result["success"]:
            # Record in applications table (use a dummy job_id since this is manual)
            try:
                await record_application(user_id, "manual-" + email_lower[:50], email_lower, subject)
            except Exception:
                pass  # dedup might fail if entry exists, that's OK
            contacted_set.add(email_lower)
            results.append({"company": item.company, "email": item.email, "status": "sent"})
        else:
            results.append({"company": item.company, "email": item.email, "status": "failed", "reason": result.get("error", "Unknown")})

        # 1 second delay between sends
        await asyncio.sleep(1)

    sent_count = sum(1 for r in results if r["status"] == "sent")
    skipped_count = sum(1 for r in results if r["status"] == "skipped")
    failed_count = sum(1 for r in results if r["status"] == "failed")

    return {
        "success": True,
        "data": {
            "results": results,
            "sent": sent_count,
            "skipped": skipped_count,
            "failed": failed_count,
            "total": len(body.recipients),
        }
    }
