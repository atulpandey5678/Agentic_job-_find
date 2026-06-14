"""
smart_apply.py — Smart Apply eligibility logic.

Pure, dependency-free module. Determines which opportunities qualify for
automated application based on similarity score, contact quality, and ATS availability.
"""
from typing import Optional
from app.models.schemas import SmartApplyThresholds


def is_eligible(
    similarity_score: float,
    contact_score: Optional[int],
    ats_available: bool,
    thresholds: SmartApplyThresholds,
) -> bool:
    """
    An opportunity is eligible when:
      ats_available is True
      OR (similarity_score >= similarity_threshold
          AND contact_score is not None
          AND contact_score >= contact_threshold)
    Pure, deterministic.
    """
    if ats_available:
        return True
    if contact_score is None:
        return False
    return (
        similarity_score >= thresholds.similarity_threshold
        and contact_score >= thresholds.contact_threshold
    )


def select_eligible(opportunities: list[dict], thresholds: SmartApplyThresholds) -> list[dict]:
    """
    Filter opportunities to those satisfying is_eligible.
    Each opportunity dict should have: similarity_score, contact_score, ats_available.
    """
    result = []
    for opp in opportunities:
        sim = opp.get("similarity_score", 0.0) or 0.0
        cscore = opp.get("contact_score")
        ats = bool(opp.get("ats_available", False))
        if is_eligible(sim, cscore, ats, thresholds):
            result.append(opp)
    return result


def apply_method_for(opp: dict) -> str:
    """
    Determine the apply method label for an opportunity.
    Returns: "ATS" | "Recruiter" | "Talent Acquisition" | "HR" | "Careers" | "Email"
    """
    if bool(opp.get("ats_available", False)):
        return "ATS"
    contact_type = opp.get("contact_type")
    if contact_type in ("Recruiter", "Talent Acquisition", "HR", "Careers", "Founder"):
        return contact_type
    return "Email"
