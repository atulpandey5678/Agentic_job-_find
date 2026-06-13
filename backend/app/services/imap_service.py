"""
imap_service.py — Gmail IMAP inbox scanner for reply detection.

Connects to Gmail IMAP (SSL, port 993) using stored App Password credentials
and searches INBOX for emails from specified HR addresses.
"""
import imaplib
import email
import logging
import socket
from email.header import decode_header
from typing import Optional

logger = logging.getLogger(__name__)

GMAIL_IMAP_HOST = "imap.gmail.com"
GMAIL_IMAP_PORT = 993
IMAP_TIMEOUT = 15  # seconds


def _decode_header_value(value: Optional[str]) -> str:
    """Decode an email header value handling encoded words."""
    if not value:
        return ""
    try:
        parts = decode_header(value)
        decoded = []
        for part, charset in parts:
            if isinstance(part, bytes):
                decoded.append(part.decode(charset or "utf-8", errors="replace"))
            else:
                decoded.append(part)
        return " ".join(decoded)
    except Exception:
        return str(value)


def _extract_body_snippet(msg: email.message.Message, max_chars: int = 200) -> str:
    """Extract the first max_chars characters of plain text body."""
    try:
        if msg.is_multipart():
            for part in msg.walk():
                content_type = part.get_content_type()
                if content_type == "text/plain":
                    payload = part.get_payload(decode=True)
                    if payload:
                        text = payload.decode(part.get_content_charset() or "utf-8", errors="replace")
                        return text.strip()[:max_chars]
        else:
            content_type = msg.get_content_type()
            if content_type == "text/plain":
                payload = msg.get_payload(decode=True)
                if payload:
                    text = payload.decode(msg.get_content_charset() or "utf-8", errors="replace")
                    return text.strip()[:max_chars]
            elif content_type == "text/html":
                # Fallback: strip HTML tags naively for snippet
                payload = msg.get_payload(decode=True)
                if payload:
                    import re
                    text = payload.decode(msg.get_content_charset() or "utf-8", errors="replace")
                    text = re.sub(r"<[^>]+>", " ", text)
                    text = re.sub(r"\s+", " ", text).strip()
                    return text[:max_chars]
    except Exception as e:
        logger.warning("Failed to extract body snippet: %s", str(e))
    return ""


def _extract_email_address(from_header: str) -> str:
    """Extract bare email address from From header like 'Name <email@example.com>'."""
    if "<" in from_header and ">" in from_header:
        return from_header.split("<")[1].split(">")[0].strip().lower()
    return from_header.strip().lower()


def check_replies_imap(gmail_address: str, app_password: str, hr_emails: list[str]) -> dict:
    """
    Connect to Gmail IMAP and search INBOX for emails FROM the given HR addresses.

    Returns:
        {"success": True, "replies": [{"from": str, "date": str, "subject": str, "snippet": str}]}
        or
        {"success": False, "error": str, "error_type": "auth"|"timeout"|"transient"}
    """
    # Sanitize credentials — same as email_service.py
    gmail_address = gmail_address.encode("ascii", errors="ignore").decode("ascii").strip()
    app_password = app_password.encode("ascii", errors="ignore").decode("ascii").strip()

    if not hr_emails:
        return {"success": True, "replies": []}

    mail = None
    try:
        # Set socket timeout for connection
        socket.setdefaulttimeout(IMAP_TIMEOUT)

        # Connect via SSL
        mail = imaplib.IMAP4_SSL(GMAIL_IMAP_HOST, GMAIL_IMAP_PORT)

        # Authenticate
        mail.login(gmail_address, app_password)

        # Select INBOX
        mail.select("INBOX", readonly=True)

        # Search for emails from each HR address
        replies = []
        seen_message_ids = set()

        for hr_email in hr_emails:
            hr_email_clean = hr_email.strip().lower()
            if not hr_email_clean:
                continue

            try:
                # Search for emails FROM this HR address
                search_criterion = f'(FROM "{hr_email_clean}")'
                status, message_ids = mail.search(None, search_criterion)

                if status != "OK" or not message_ids[0]:
                    continue

                # Process each matching email
                for msg_id in message_ids[0].split():
                    msg_id_str = msg_id.decode() if isinstance(msg_id, bytes) else str(msg_id)
                    if msg_id_str in seen_message_ids:
                        continue
                    seen_message_ids.add(msg_id_str)

                    try:
                        status, msg_data = mail.fetch(msg_id, "(RFC822)")
                        if status != "OK" or not msg_data[0]:
                            continue

                        raw_email = msg_data[0][1]
                        msg = email.message_from_bytes(raw_email)

                        from_addr = _extract_email_address(_decode_header_value(msg.get("From", "")))
                        date_str = _decode_header_value(msg.get("Date", ""))
                        subject = _decode_header_value(msg.get("Subject", ""))
                        snippet = _extract_body_snippet(msg, 200)

                        replies.append({
                            "from": from_addr,
                            "date": date_str,
                            "subject": subject,
                            "snippet": snippet,
                        })
                    except Exception as e:
                        logger.warning("Failed to parse email %s: %s", msg_id_str, str(e))
                        continue

            except Exception as e:
                logger.warning("Failed to search for emails from %s: %s", hr_email_clean, str(e))
                continue

        return {"success": True, "replies": replies}

    except imaplib.IMAP4.error as e:
        error_str = str(e).lower()
        if "auth" in error_str or "login" in error_str or "credential" in error_str or "invalid" in error_str:
            logger.error("IMAP auth failed for %s: %s", gmail_address, str(e))
            return {
                "success": False,
                "error": "Gmail authentication failed. Check your App Password and ensure 2-Step Verification is enabled.",
                "error_type": "auth",
            }
        else:
            logger.error("IMAP error for %s: %s", gmail_address, str(e))
            return {
                "success": False,
                "error": "Could not connect to Gmail. Please try again in a few minutes.",
                "error_type": "transient",
            }

    except (socket.timeout, TimeoutError, OSError) as e:
        logger.error("IMAP timeout/connection error for %s: %s", gmail_address, str(e))
        return {
            "success": False,
            "error": "Gmail IMAP is temporarily unavailable. Please try again later.",
            "error_type": "timeout",
        }

    except Exception as e:
        logger.error("Unexpected IMAP error for %s: %s", gmail_address, str(e), exc_info=True)
        return {
            "success": False,
            "error": "Could not connect to Gmail. Please try again in a few minutes.",
            "error_type": "transient",
        }

    finally:
        # Always close IMAP connection
        socket.setdefaulttimeout(None)  # Reset default timeout
        if mail:
            try:
                mail.close()
            except Exception:
                pass
            try:
                mail.logout()
            except Exception:
                pass
