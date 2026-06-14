import logging
from fastapi import APIRouter, BackgroundTasks
from app.models.schemas import MatchRunRequest, SmartApplyRequest, SmartApplyThresholds
from app.agents.match_engine import run_match_engine
from app.repositories.match_repo import get_matches_for_user
from app.services.smart_apply import is_eligible, apply_method_for

router = APIRouter(prefix="/match", tags=["Match"])
logger = logging.getLogger(__name__)

_active_matches: dict = {}


@router.post("/run")
async def run_match(request: MatchRunRequest, background_tasks: BackgroundTasks):
    if _active_matches.get(request.user_id):
        return {"success": True, "message": "Match engine already running", "data": {"status": "running"}}

    _active_matches[request.user_id] = True

    async def run_and_clear():
        try:
            await run_match_engine(request.user_id)
            logger.info("Match engine finished for user %s", request.user_id[:8])
        except Exception as e:
            logger.error("Match engine failed for %s: %s", request.user_id, str(e))
        finally:
            _active_matches.pop(request.user_id, None)

    background_tasks.add_task(run_and_clear)
    return {"success": True, "message": "Match engine started", "data": {"status": "started"}}


@router.get("/status/{user_id}")
async def get_match_status(user_id: str):
    """Poll endpoint — returns whether the match engine is still running."""
    running = bool(_active_matches.get(user_id))
    return {"success": True, "data": {"running": running}}


@router.post("/smart-apply/eligible")
async def smart_apply_eligible(request: SmartApplyRequest):
    """
    Return the list of opportunities eligible for Smart Apply given the
    user's thresholds. Eligible = (similarity >= sim_threshold AND
    contact_score >= contact_threshold) OR ats_available.
    Sending is performed per-job by the frontend (reusing /send/{job_id}).
    """
    matches = await get_matches_for_user(request.user_id)
    thresholds = SmartApplyThresholds(
        similarity_threshold=request.similarity_threshold,
        contact_threshold=request.contact_threshold,
    )

    eligible = []
    for m in matches:
        job = m.get("jobs") or {}
        contact = m.get("contact") or {}
        ats_type = job.get("ats_type")
        ats_available = bool(ats_type)
        contact_score = contact.get("contact_score")
        similarity = m.get("score") or 0.0

        if is_eligible(similarity, contact_score, ats_available, thresholds):
            opp = {
                "job_id": m.get("job_id"),
                "company_name": job.get("company_name"),
                "job_title": job.get("job_title"),
                "similarity_score": similarity,
                "contact_email": contact.get("email") or None,
                "contact_type": contact.get("contact_type") or None,
                "contact_score": contact_score,
                "ats_available": ats_available,
                "ats_type": ats_type or None,
            }
            opp["apply_method"] = apply_method_for({
                "ats_available": ats_available,
                "contact_type": contact.get("contact_type"),
            })
            eligible.append(opp)

    return {"success": True, "data": {"eligible": eligible, "count": len(eligible)}}


@router.get("/{user_id}")
async def get_matches(user_id: str):
    matches = await get_matches_for_user(user_id)

    formatted = []
    for m in matches:
        job = m.get("jobs") or {}
        # match_repo.get_matches_for_user returns m["contact"] as a single dict
        contact = m.get("contact") or {}

        ats_type = job.get("ats_type")
        ats_available = bool(ats_type)
        contact_type = contact.get("contact_type")

        # Determine apply method (ATS takes priority over contact)
        if ats_available:
            apply_method = "ATS"
        elif contact_type in ("Recruiter", "Talent Acquisition", "HR", "Careers", "Founder"):
            apply_method = contact_type
        elif contact.get("email"):
            apply_method = "Email"
        else:
            apply_method = "None"

        formatted.append({
            "job_id": m.get("job_id"),
            "company_name": job.get("company_name"),
            "job_title": job.get("job_title"),
            "location": job.get("location"),
            "job_url": job.get("job_url"),
            "source": job.get("source"),
            "score": m.get("score"),
            "matched_skills": m.get("matched_skills", []),
            "missing_skills": m.get("missing_skills", []),
            "contact_email": contact.get("email") or None,
            "contact_source": contact.get("source") or None,
            "contact_confidence": contact.get("confidence") or None,
            "contact_type": contact_type or None,
            "contact_score": contact.get("contact_score"),
            "ats_type": ats_type or None,
            "ats_url": job.get("ats_url") or None,
            "ats_available": ats_available,
            "apply_method": apply_method,
        })

    return {"success": True, "data": formatted}
