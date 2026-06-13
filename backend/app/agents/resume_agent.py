import logging
from app.services.pdf_service import extract_pdf_text
from app.services.openai_service import extract_resume
from app.repositories.profile_repo import create_profile, get_profile

logger = logging.getLogger(__name__)


async def process_resume(user_id: str, filename: str, pdf_bytes: bytes) -> dict:
    logger.info("Processing resume for user %s", user_id)
    
    resume_text = extract_pdf_text(pdf_bytes)
    logger.info("Extracted %d chars from PDF", len(resume_text))
    
    extracted = await extract_resume(resume_text)
    logger.info("OpenAI extracted %d skills", len(extracted.skills))
    
    profile = await create_profile(user_id, filename, resume_text, extracted)
    logger.info("Profile created: %s", profile["id"])
    
    return {
        "profile_id": profile["id"],
        "extracted": extracted.model_dump(),
        "resume_text_length": len(resume_text),
    }
