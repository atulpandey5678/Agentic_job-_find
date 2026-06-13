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


async def save_contact(job_id: str, email: str, source: str, confidence: str) -> dict:
    sb = get_supabase()
    existing = sb.table("contacts").select("id").eq("job_id", job_id).execute()
    if existing.data:
        result = sb.table("contacts").update({
            "email": email, "source": source, "confidence": confidence
        }).eq("job_id", job_id).execute()
    else:
        result = sb.table("contacts").insert({
            "job_id": job_id,
            "email": email,
            "source": source,
            "confidence": confidence,
        }).execute()
    return result.data[0]


async def get_contact_for_job(job_id: str) -> Optional[dict]:
    sb = get_supabase()
    result = sb.table("contacts").select("*").eq("job_id", job_id).limit(1).execute()
    return result.data[0] if result.data else None
