"""
contact_classifier.py — Classify and score email contacts by hiring relevance.

Pure, dependency-free module. The core of contact quality ranking.
"""
from typing import Optional

CONTACT_TYPES = [
    "Recruiter", "Talent Acquisition", "HR", "Careers", "Founder",
    "General Contact", "Support", "Sales", "Info",
]

CONTACT_TYPE_SCORES: dict[str, int] = {
    "Recruiter": 100,
    "Talent Acquisition": 95,
    "HR": 90,
    "Careers": 85,
    "Founder": 70,
    "General Contact": 20,
    "Support": 10,
    "Sales": 5,
    "Info": 5,
}

DEFAULT_CONTACT_THRESHOLD = 70

# Priority order for tie-breaking (index = priority, lower = higher priority)
_TYPE_PRIORITY = {t: i for i, t in enumerate(CONTACT_TYPES)}


def classify_contact(
    email: str,
    page_url: str = "",
    page_title: str = "",
    is_small_startup: bool = False,
) -> str:
    """
    Classify Contact_Type from the email local-part AND page context.
    Returns a value always within CONTACT_TYPES.
    Founder only when is_small_startup is True, else General Contact.
    """
    if not email or "@" not in email:
        return "General Contact"

    local = email.split("@")[0].lower().strip()
    ctx = f"{(page_url or '').lower()} {(page_title or '').lower()}"

    # Founder signals (restricted to small startups)
    founder_signals = ["founder", "ceo", "cofounder", "co-founder"]
    if any(s in local for s in founder_signals):
        return "Founder" if is_small_startup else "General Contact"

    # Recruiter
    if any(s in local for s in ["recruit", "recruiter", "recruiting", "recruitment"]):
        return "Recruiter"

    # Talent Acquisition
    if "talent" in local or "ta@" in (email.lower()) or local == "ta":
        return "Talent Acquisition"

    # HR
    if local in ("hr", "humanresources", "people") or local.startswith("hr") or "humanresources" in local or "people" in local:
        return "HR"

    # Careers / Jobs / Hiring
    if any(s in local for s in ["career", "careers", "jobs", "hiring", "join", "work", "apply", "join-us", "joinus"]):
        return "Careers"

    # Support
    if any(s in local for s in ["support", "help", "helpdesk", "service"]):
        return "Support"

    # Sales
    if any(s in local for s in ["sales", "biz", "business", "partnership", "partner"]):
        return "Sales"

    # Info
    if any(s in local for s in ["info", "hello", "hi", "contact-info"]):
        return "Info"

    # Page-context fallback: if found on a careers/jobs page, lean Careers
    if any(s in ctx for s in ["career", "jobs", "hiring", "join-us", "work-with-us"]):
        return "Careers"

    # General contact (e.g. contact@, enquiry@, or unknown)
    return "General Contact"


def score_contact(contact_type: str) -> int:
    """Deterministic Contact_Type -> Contact_Score. Unknown types score 0."""
    return CONTACT_TYPE_SCORES.get(contact_type, 0)


def best_contact(contacts: list) -> Optional[object]:
    """
    Return the contact with the highest contact_score.
    Ties broken by CONTACT_TYPES priority order (Recruiter first).
    Accepts list of objects/dicts with .contact_score/.contact_type
    or ["contact_score"]/["contact_type"]. None for empty input.
    """
    if not contacts:
        return None

    def get(c, key):
        if isinstance(c, dict):
            return c.get(key)
        return getattr(c, key, None)

    def sort_key(c):
        score = get(c, "contact_score") or 0
        ctype = get(c, "contact_type") or "General Contact"
        priority = _TYPE_PRIORITY.get(ctype, len(CONTACT_TYPES))
        # Higher score first (negate), then lower priority index first
        return (-score, priority)

    return sorted(contacts, key=sort_key)[0]


def get_email_confidence(email: str) -> str:
    """Backward-compatible confidence label derived from the scored contact type."""
    ctype = classify_contact(email)
    score = score_contact(ctype)
    if score >= 95:
        return "Very High"
    if score >= 85:
        return "High"
    if score >= 70:
        return "Medium"
    return "Low"
