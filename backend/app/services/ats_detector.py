"""
ats_detector.py — Detect Applicant Tracking System (ATS) providers from URLs.

Pure, dependency-free module. No network calls. Detection is driven by the
apply URL and company website that the job search already returns.
"""
from typing import Optional
from urllib.parse import urlparse

# Known ATS host patterns (substring match on the URL host, case-insensitive)
ATS_PATTERNS: dict[str, list[str]] = {
    "Greenhouse": ["boards.greenhouse.io", "job-boards.greenhouse.io", "greenhouse.io"],
    "Lever": ["jobs.lever.co", "lever.co"],
    "Ashby": ["jobs.ashbyhq.com", "ashbyhq.com"],
    "Workday": ["myworkdayjobs.com", "myworkday.com"],
    "BambooHR": ["bamboohr.com"],
    "SmartRecruiters": ["jobs.smartrecruiters.com", "careers.smartrecruiters.com", "smartrecruiters.com"],
}


def _host_of(url: str) -> str:
    """Extract lowercase host from a URL; defensive against malformed input."""
    if not url or not isinstance(url, str):
        return ""
    try:
        # Add scheme if missing so urlparse extracts the host correctly
        candidate = url if "://" in url else "http://" + url
        return (urlparse(candidate).netloc or "").lower()
    except Exception:
        return ""


def _match_url(url: str) -> Optional[dict]:
    """Check a single URL against all ATS patterns. Returns first match or None."""
    host = _host_of(url)
    if not host:
        return None
    for ats_type, patterns in ATS_PATTERNS.items():
        for pat in patterns:
            if pat.lower() in host:
                return {"ats_type": ats_type, "ats_url": url}
    return None


def detect_ats(apply_url: str = "", company_url: str = "") -> Optional[dict]:
    """
    Detect ATS provider. Checks apply_url first, then company_url.
    Returns {"ats_type": str, "ats_url": str} for the first match, else None.
    Pure & deterministic; never raises.
    """
    match = _match_url(apply_url or "")
    if match:
        return match
    match = _match_url(company_url or "")
    if match:
        return match
    return None


def is_ats_available(job: dict) -> bool:
    """True when the job dict has a non-empty ats_type (the DIRECT ATS APPLICATION marker)."""
    if not isinstance(job, dict):
        return False
    return bool((job.get("ats_type") or "").strip())
