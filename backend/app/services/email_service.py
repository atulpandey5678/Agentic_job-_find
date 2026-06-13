"""
email_service.py — Gmail SMTP email sender using App Password.

Uses Python's modern EmailMessage API (not legacy MIMEMultipart)
to properly handle UTF-8 subjects, bodies, and attachment filenames.
"""
import smtplib
import logging
import base64
from email.message import EmailMessage
from typing import Optional

logger = logging.getLogger(__name__)

GMAIL_SMTP_HOST = "smtp.gmail.com"
GMAIL_SMTP_PORT = 587


def send_email(
    from_email: str,
    app_password: str,
    to_email: str,
    subject: str,
    body: str,
    attachments: Optional[list[dict]] = None,
) -> dict:
    """
    Send an email via Gmail SMTP with App Password auth.

    attachments: list of {"filename": str, "content_b64": str, "mime_type": str}
    Returns {"success": True} or {"success": False, "error": str}
    """
    try:
        # Sanitize credentials — app passwords must be pure ASCII.
        # Copy-pasting from some sources introduces invisible Unicode characters.
        from_email = from_email.encode("ascii", errors="ignore").decode("ascii").strip()
        app_password = app_password.encode("ascii", errors="ignore").decode("ascii").strip()

        msg = EmailMessage()
        msg["From"] = from_email
        msg["To"] = to_email
        msg["Subject"] = subject  # EmailMessage handles UTF-8 natively
        msg.set_content(body)     # Sets plain text body with proper charset

        # Attachments
        if attachments:
            for att in attachments:
                try:
                    content = base64.b64decode(att["content_b64"])
                    mime_type = att.get("mime_type", "application/octet-stream")
                    maintype, subtype = mime_type.split("/", 1)

                    msg.add_attachment(
                        content,
                        maintype=maintype,
                        subtype=subtype,
                        filename=att["filename"],
                    )
                except Exception as e:
                    logger.warning("Failed to attach %s: %s", att.get("filename"), str(e))

        # Send
        with smtplib.SMTP(GMAIL_SMTP_HOST, GMAIL_SMTP_PORT) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(from_email, app_password)
            server.send_message(msg)

        logger.info("Email sent from %s to %s — subject: %s", from_email, to_email, subject)
        return {"success": True}

    except smtplib.SMTPAuthenticationError:
        return {
            "success": False,
            "error": "Gmail authentication failed. Check your email address and App Password. Make sure 2-Step Verification is ON and you used an App Password (not your regular password).",
        }
    except smtplib.SMTPRecipientsRefused:
        return {"success": False, "error": f"Recipient address rejected: {to_email}"}
    except smtplib.SMTPException as e:
        return {"success": False, "error": f"SMTP error: {str(e)}"}
    except Exception as e:
        logger.error("Email send failed with error: %s", str(e), exc_info=True)
        return {"success": False, "error": str(e)}


def test_smtp_connection(from_email: str, app_password: str) -> dict:
    """
    Verify Gmail credentials without sending an email.
    Returns {"success": True, "email": from_email} or {"success": False, "error": str}
    """
    try:
        # Sanitize — same as send_email
        from_email = from_email.encode("ascii", errors="ignore").decode("ascii").strip()
        app_password = app_password.encode("ascii", errors="ignore").decode("ascii").strip()

        with smtplib.SMTP(GMAIL_SMTP_HOST, GMAIL_SMTP_PORT, timeout=10) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(from_email, app_password)
        return {"success": True, "email": from_email}
    except smtplib.SMTPAuthenticationError:
        return {
            "success": False,
            "error": "Authentication failed. Make sure: 1) 2-Step Verification is enabled on your Google account, 2) You created an App Password at myaccount.google.com → Security → App Passwords, 3) You're using the 16-character App Password, not your regular Gmail password.",
        }
    except Exception as e:
        return {"success": False, "error": str(e)}
