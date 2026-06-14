import logging
from typing import Optional, List
from app.repositories.profile_repo import get_supabase
from app.models.schemas import JobRequirements

logger = logging.getLogger(__name__)


async def save_job(user_id: str, job_data: dict) -> dict:
    sb = get_supabase()
    job_data["user_id"] = user_id
    # company_url, ats_type, ats_url are V2 bonus fields.
    # Try with them first; if DB raises unknown column, retry without the V2 extras.
    try:
        result = sb.table("jobs").insert(job_data).execute()
        return result.data[0]
    except Exception as e:
        err = str(e)
        if any(col in err for col in ("company_url", "ats_type", "ats_url")):
            logger.warning("V2 column(s) not in DB yet — saving without company_url/ats fields")
            for col in ("company_url", "ats_type", "ats_url"):
                job_data.pop(col, None)
            result = sb.table("jobs").insert(job_data).execute()
            return result.data[0]
        raise


async def delete_jobs_for_user(user_id: str) -> None:
    sb = get_supabase()
    sb.table("jobs").delete().eq("user_id", user_id).execute()
    logger.info("Deleted old jobs for user %s", user_id)


async def save_job_requirements(job_id: str, requirements: JobRequirements) -> dict:
    sb = get_supabase()
    result = sb.table("job_requirements").insert({
        "job_id": job_id,
        "required_skills": [s.lower().strip() for s in requirements.skills],
        "structured_json": requirements.model_dump(),
    }).execute()
    return result.data[0]


async def get_jobs_for_user(user_id: str) -> List[dict]:
    sb = get_supabase()
    result = sb.table("jobs").select("*").eq("user_id", user_id).order("created_at", desc=True).execute()
    return result.data


async def get_job_with_requirements(job_id: str) -> Optional[dict]:
    sb = get_supabase()
    job_result = sb.table("jobs").select("*").eq("id", job_id).single().execute()
    req_result = sb.table("job_requirements").select("*").eq("job_id", job_id).limit(1).execute()
    
    if not job_result.data:
        return None
    
    job = job_result.data
    job["requirements"] = req_result.data[0] if req_result.data else None
    return job
