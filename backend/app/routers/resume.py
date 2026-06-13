import logging
import traceback
from fastapi import APIRouter, UploadFile, File, HTTPException, Form
from app.agents.resume_agent import process_resume
from app.repositories.profile_repo import get_profile

router = APIRouter(prefix="/resume", tags=["Resume"])
logger = logging.getLogger(__name__)


@router.post("/upload")
async def upload_resume(
    file: UploadFile = File(...),
    user_id: str = Form(...),
):
    # Validate file type
    filename = file.filename or ""
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted. Please upload a .pdf file.")

    pdf_bytes = await file.read()

    # Validate file size
    if len(pdf_bytes) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large. Maximum size is 10MB.")

    if len(pdf_bytes) < 100:
        raise HTTPException(status_code=400, detail="File appears to be empty or corrupt.")

    logger.info("Resume upload: %s (%d bytes) for user %s", filename, len(pdf_bytes), user_id[:8])

    try:
        result = await process_resume(user_id, filename, pdf_bytes)
        return {"success": True, "message": "Resume processed successfully", "data": result}

    except ValueError as e:
        # Known validation errors (e.g. empty PDF, no text extracted)
        logger.warning("Resume validation error for user %s: %s", user_id[:8], str(e))
        raise HTTPException(status_code=422, detail=str(e))

    except Exception as e:
        # Log full traceback for debugging
        logger.error(
            "Resume processing failed for user %s:\n%s",
            user_id[:8],
            traceback.format_exc(),
        )
        # Return a helpful message, not just "Failed to process resume"
        err_str = str(e).lower()
        if "openai" in err_str or "api" in err_str:
            detail = "OpenAI API error — check your OPENAI_API_KEY and account credits."
        elif "supabase" in err_str or "database" in err_str or "postgrest" in err_str:
            detail = "Database error — check Supabase connection and schema."
        elif "pdf" in err_str or "text" in err_str:
            detail = "Could not read PDF — try a different file or ensure the PDF has selectable text (not a scanned image)."
        else:
            detail = f"Processing error: {str(e)}"
        raise HTTPException(status_code=500, detail=detail)


@router.get("/{user_id}")
async def get_resume_profile(user_id: str):
    profile = await get_profile(user_id)
    if not profile:
        raise HTTPException(status_code=404, detail="No profile found. Please upload your resume first.")
    return {"success": True, "data": profile}
