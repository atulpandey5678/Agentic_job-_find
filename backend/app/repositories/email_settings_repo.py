"""
email_settings_repo.py — stores per-user Gmail settings + email template
+ attachments in Supabase, plus application tracking.

Tables used:
  email_settings  — Gmail credentials + template
  applications    — tracks which jobs the user has applied to
"""
import logging
from typing import Optional
from app.repositories.profile_repo import get_supabase

logger = logging.getLogger(__name__)


# ─── Email Settings ────────────────────────────────────────────────────────────

async def get_email_settings(user_id: str) -> Optional[dict]:
    sb = get_supabase()
    result = (
        sb.table("email_settings")
        .select("*")
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )
    return result.data[0] if result.data else None


async def save_email_settings(user_id: str, data: dict) -> dict:
    """Upsert email settings for a user."""
    sb = get_supabase()
    existing = (
        sb.table("email_settings")
        .select("id")
        .eq("user_id", user_id)
        .execute()
    )
    if existing.data:
        result = (
            sb.table("email_settings")
            .update({**data, "user_id": user_id})
            .eq("user_id", user_id)
            .execute()
        )
    else:
        result = (
            sb.table("email_settings")
            .insert({**data, "user_id": user_id})
            .execute()
        )
    return result.data[0]


# ─── Attachments ───────────────────────────────────────────────────────────────

async def save_attachment(user_id: str, filename: str, content_b64: str, mime_type: str) -> dict:
    sb = get_supabase()
    result = sb.table("email_attachments").insert({
        "user_id": user_id,
        "filename": filename,
        "content_b64": content_b64,
        "mime_type": mime_type,
    }).execute()
    return result.data[0]


async def get_attachments(user_id: str) -> list[dict]:
    sb = get_supabase()
    result = (
        sb.table("email_attachments")
        .select("id, filename, mime_type, created_at")  # never return content_b64 in list
        .eq("user_id", user_id)
        .order("created_at", desc=False)
        .execute()
    )
    return result.data or []


async def get_attachment_with_content(attachment_id: str, user_id: str) -> Optional[dict]:
    sb = get_supabase()
    result = (
        sb.table("email_attachments")
        .select("*")
        .eq("id", attachment_id)
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )
    return result.data[0] if result.data else None


async def delete_attachment(attachment_id: str, user_id: str) -> bool:
    sb = get_supabase()
    sb.table("email_attachments").delete().eq("id", attachment_id).eq("user_id", user_id).execute()
    return True


async def get_all_attachments_with_content(user_id: str) -> list[dict]:
    sb = get_supabase()
    result = (
        sb.table("email_attachments")
        .select("*")
        .eq("user_id", user_id)
        .execute()
    )
    return result.data or []


# ─── Application Tracking ──────────────────────────────────────────────────────

async def record_application(user_id: str, job_id: str, to_email: str, subject: str) -> dict:
    sb = get_supabase()
    result = sb.table("applications").insert({
        "user_id": user_id,
        "job_id": job_id,
        "to_email": to_email,
        "subject": subject,
    }).execute()
    return result.data[0]


async def get_applications_for_user(user_id: str) -> list[dict]:
    sb = get_supabase()
    result = (
        sb.table("applications")
        .select("id, job_id, to_email, subject, sent_at, reply_status, replied_at, reply_subject, reply_snippet")
        .eq("user_id", user_id)
        .execute()
    )
    return result.data or []


async def update_application_reply(
    application_id: str,
    reply_status: str,
    replied_at: str,
    reply_subject: str,
    reply_snippet: str,
) -> dict:
    """Update an application row with reply metadata."""
    sb = get_supabase()
    result = (
        sb.table("applications")
        .update({
            "reply_status": reply_status,
            "replied_at": replied_at,
            "reply_subject": reply_subject,
            "reply_snippet": reply_snippet,
        })
        .eq("id", application_id)
        .execute()
    )
    return result.data[0] if result.data else {}


async def has_applied(user_id: str, job_id: str) -> bool:
    sb = get_supabase()
    result = (
        sb.table("applications")
        .select("id")
        .eq("user_id", user_id)
        .eq("job_id", job_id)
        .limit(1)
        .execute()
    )
    return bool(result.data)


async def has_emailed_address(user_id: str, to_email: str) -> bool:
    """Check if this user has EVER sent an email to this address (across all jobs/searches)."""
    sb = get_supabase()
    result = (
        sb.table("applications")
        .select("id")
        .eq("user_id", user_id)
        .eq("to_email", to_email.strip().lower())
        .limit(1)
        .execute()
    )
    return bool(result.data)


async def get_all_contacted_emails(user_id: str) -> list[str]:
    """Get all email addresses this user has ever contacted."""
    sb = get_supabase()
    result = (
        sb.table("applications")
        .select("to_email")
        .eq("user_id", user_id)
        .execute()
    )
    return list(set(r["to_email"].strip().lower() for r in (result.data or []) if r.get("to_email")))
