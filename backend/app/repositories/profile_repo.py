import logging
from typing import Optional
from supabase import create_client, Client
from app.config import get_settings
from app.models.schemas import ResumeExtracted

logger = logging.getLogger(__name__)
settings = get_settings()

_supabase: Optional[Client] = None


def get_supabase() -> Client:
    global _supabase
    if _supabase is None:
        _supabase = create_client(settings.supabase_url, settings.supabase_service_role_key)
    return _supabase


async def create_profile(user_id: str, resume_filename: str, resume_text: str, extracted: ResumeExtracted) -> dict:
    sb = get_supabase()

    # Check for existing profile — delete it so we can re-upload cleanly
    existing = sb.table("profiles").select("id").eq("user_id", user_id).execute()
    if existing.data:
        old_id = existing.data[0]["id"]
        # Delete old skills first (FK constraint)
        sb.table("resume_skills").delete().eq("profile_id", old_id).execute()
        # Delete old profile
        sb.table("profiles").delete().eq("id", old_id).execute()
        logger.info("Deleted old profile %s for re-upload", old_id)

    result = sb.table("profiles").insert({
        "user_id": user_id,
        "resume_filename": resume_filename,
        "resume_text": resume_text,
        "extracted_json": extracted.model_dump(),
    }).execute()

    profile = result.data[0]
    profile_id = profile["id"]

    if extracted.skills:
        skill_rows = [{"profile_id": profile_id, "skill": s.lower().strip()} for s in extracted.skills if s.strip()]
        if skill_rows:
            sb.table("resume_skills").insert(skill_rows).execute()

    logger.info("Profile created: %s with %d skills", profile_id, len(extracted.skills))
    return profile


async def get_profile(user_id: str) -> Optional[dict]:
    sb = get_supabase()
    result = sb.table("profiles").select("*").eq("user_id", user_id).order("created_at", desc=True).limit(1).execute()
    return result.data[0] if result.data else None


async def get_resume_skills(profile_id: str) -> list[str]:
    sb = get_supabase()
    result = sb.table("resume_skills").select("skill").eq("profile_id", profile_id).execute()
    return [row["skill"] for row in result.data]


async def save_search_intents(user_id: str, intents: list[str]) -> dict:
    """Persist Search_Intents to profiles.search_intents (TEXT[]).
    Defensive: logs and skips if the column doesn't exist yet."""
    sb = get_supabase()
    try:
        result = (
            sb.table("profiles")
            .update({"search_intents": intents})
            .eq("user_id", user_id)
            .execute()
        )
        return result.data[0] if result.data else {}
    except Exception as e:
        logger.warning("Could not save search_intents (column may not exist yet): %s", str(e))
        return {}


async def get_search_intents(user_id: str) -> list[str]:
    """Return persisted Search_Intents, or [] if none."""
    sb = get_supabase()
    try:
        result = (
            sb.table("profiles")
            .select("search_intents")
            .eq("user_id", user_id)
            .limit(1)
            .execute()
        )
        if result.data and result.data[0].get("search_intents"):
            return result.data[0]["search_intents"]
    except Exception as e:
        logger.warning("Could not load search_intents: %s", str(e))
    return []
