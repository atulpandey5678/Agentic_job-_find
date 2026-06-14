import logging
from typing import List, Optional
from app.repositories.profile_repo import get_supabase

logger = logging.getLogger(__name__)


async def save_match(user_id: str, job_id: str, score: float, matched: List[str], missing: List[str]) -> dict:
    sb = get_supabase()
    # Upsert: if match for this (user_id, job_id) exists, update it
    existing = sb.table("job_matches").select("id").eq("user_id", user_id).eq("job_id", job_id).execute()
    if existing.data:
        result = sb.table("job_matches").update({
            "score": round(score, 2),
            "matched_skills": matched,
            "missing_skills": missing,
        }).eq("id", existing.data[0]["id"]).execute()
    else:
        result = sb.table("job_matches").insert({
            "user_id": user_id,
            "job_id": job_id,
            "score": round(score, 2),
            "matched_skills": matched,
            "missing_skills": missing,
        }).execute()
    return result.data[0]


async def get_matches_for_user(user_id: str) -> List[dict]:
    """
    Fetch job_matches + join jobs.  Then separately fetch contacts per job_id
    and merge them in Python.  This avoids the broken Supabase join
    job_matches→contacts (no direct FK exists; contacts.job_id→jobs.id).
    """
    sb = get_supabase()

    # 1. Fetch matches with job details
    try:
        result = (
            sb.table("job_matches")
            .select("*, jobs(id, company_name, job_title, location, job_url, source, ats_type, ats_url, company_url)")
            .eq("user_id", user_id)
            .order("score", desc=True)
            .execute()
        )
    except Exception as e:
        # Defensive: ats columns may not exist yet — fall back to base job columns
        logger.warning("jobs select with ats columns failed (%s); retrying base columns", str(e))
        result = (
            sb.table("job_matches")
            .select("*, jobs(id, company_name, job_title, location, job_url, source)")
            .eq("user_id", user_id)
            .order("score", desc=True)
            .execute()
        )
    matches = result.data or []

    if not matches:
        return []

    # 2. Collect all job_ids and fetch contacts in one query
    job_ids = [m.get("job_id") for m in matches if m.get("job_id")]
    contacts_by_job: dict = {}
    if job_ids:
        try:
            c_result = (
                sb.table("contacts")
                .select("job_id, email, source, confidence, contact_type, contact_score, source_url, page_title")
                .in_("job_id", job_ids)
                .execute()
            )
        except Exception as e:
            # Defensive: new V2 columns may not exist yet — fall back to base columns
            logger.warning("contacts select with V2 columns failed (%s); retrying base columns", str(e))
            c_result = (
                sb.table("contacts")
                .select("job_id, email, source, confidence")
                .in_("job_id", job_ids)
                .execute()
            )
        for c in (c_result.data or []):
            contacts_by_job[c["job_id"]] = c

    # 3. Merge contacts into matches
    for m in matches:
        contact = contacts_by_job.get(m.get("job_id"), {})
        m["contact"] = contact  # single dict, not array

    return matches


async def save_contact(
    job_id: str,
    email: str,
    source: str,
    confidence: str,
    contact_type: Optional[str] = None,
    contact_score: Optional[int] = None,
    source_url: Optional[str] = None,
    page_title: Optional[str] = None,
) -> dict:
    sb = get_supabase()
    payload = {
        "email": email,
        "source": source,
        "confidence": confidence,
    }
    # Add new V2 fields if provided
    extras = {}
    if contact_type is not None:
        extras["contact_type"] = contact_type
    if contact_score is not None:
        extras["contact_score"] = contact_score
    if source_url is not None:
        extras["source_url"] = source_url
    if page_title is not None:
        extras["page_title"] = page_title

    full_payload = {**payload, **extras}
    existing = sb.table("contacts").select("id").eq("job_id", job_id).execute()

    try:
        if existing.data:
            result = sb.table("contacts").update(full_payload).eq("job_id", job_id).execute()
        else:
            result = sb.table("contacts").insert({"job_id": job_id, **full_payload}).execute()
        return result.data[0]
    except Exception as e:
        # Defensive: new columns may not exist yet — retry with base fields only
        logger.warning("save_contact with V2 fields failed (%s); retrying base fields", str(e))
        if existing.data:
            result = sb.table("contacts").update(payload).eq("job_id", job_id).execute()
        else:
            result = sb.table("contacts").insert({"job_id": job_id, **payload}).execute()
        return result.data[0]


async def get_contact_for_job(job_id: str) -> Optional[dict]:
    sb = get_supabase()
    result = sb.table("contacts").select("*").eq("job_id", job_id).limit(1).execute()
    return result.data[0] if result.data else None
