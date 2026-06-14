import logging
from app.services.pdf_service import extract_pdf_text
from app.services.openai_service import extract_resume, expand_resume_roles
from app.repositories.profile_repo import create_profile, get_profile, save_search_intents

logger = logging.getLogger(__name__)


async def process_resume(user_id: str, filename: str, pdf_bytes: bytes) -> dict:
    logger.info("Processing resume for user %s", user_id)

    resume_text = extract_pdf_text(pdf_bytes)
    logger.info("Extracted %d chars from PDF", len(resume_text))

    extracted = await extract_resume(resume_text)
    logger.info("OpenAI extracted %d skills", len(extracted.skills))

    profile = await create_profile(user_id, filename, resume_text, extracted)
    logger.info("Profile created: %s", profile["id"])

    # ── Module 1: Role Expansion ──
    # Generate 8-10 role-title Search_Intents to maximize discovery coverage.
    search_intents = []
    try:
        expansion = await expand_resume_roles(extracted)
        if expansion.search_intents:
            search_intents = expansion.search_intents
            await save_search_intents(user_id, search_intents)
            logger.info("Generated %d search intents for user %s", len(search_intents), user_id[:8])
    except Exception as e:
        logger.warning("Role expansion failed (non-fatal): %s", str(e))

    return {
        "profile_id": profile["id"],
        "extracted": extracted.model_dump(),
        "resume_text_length": len(resume_text),
        "search_intents": search_intents,
    }
