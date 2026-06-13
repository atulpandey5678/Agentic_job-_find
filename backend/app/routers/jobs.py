import logging
import asyncio
import json
import re as _re
from fastapi import APIRouter, BackgroundTasks
from fastapi.responses import StreamingResponse
from app.models.schemas import JobSearchRequest
from app.agents.job_agent import run_job_search
from app.repositories.job_repo import get_jobs_for_user, delete_jobs_for_user

router = APIRouter(prefix="/jobs", tags=["Jobs"])
logger = logging.getLogger(__name__)

# Track active searches and their progress logs
_active_searches: dict = {}
_search_logs: dict = {}  # user_id -> list of log messages


def _add_log(user_id: str, message: str):
    if user_id not in _search_logs:
        _search_logs[user_id] = []
    _search_logs[user_id].append(message)
    logger.info("[JobSearch][%s] %s", user_id[:8], message)


@router.post("/search")
async def search_jobs(request: JobSearchRequest, background_tasks: BackgroundTasks):
    key = request.user_id
    if _active_searches.get(key):
        return {"success": True, "message": "Search already running", "data": {"status": "running"}}

    _active_searches[key] = True
    _search_logs[key] = []  # Reset logs

    async def run_and_clear():
        try:
            _add_log(key, f"Clearing previous search results...")
            await delete_jobs_for_user(key)          # ← clear old jobs first
            _add_log(key, f"Starting job search for: {request.query}")
            await run_job_search(request.user_id, request.query, log_fn=lambda m: _add_log(key, m))
            _add_log(key, "Search complete!")
        except Exception as e:
            _add_log(key, f"Search error: {str(e)}")
            logger.error("Job search failed for %s: %s", key, str(e))
        finally:
            _active_searches.pop(key, None)

    background_tasks.add_task(run_and_clear)
    return {"success": True, "message": "Job search started", "data": {"status": "started", "query": request.query}}


@router.get("/progress/{user_id}")
async def get_search_progress(user_id: str):
    """SSE endpoint — streams live progress logs."""
    async def event_stream():
        sent_count = 0
        is_running = True
        while is_running:
            logs = _search_logs.get(user_id, [])
            while sent_count < len(logs):
                msg = logs[sent_count]
                yield f"data: {json.dumps({'log': msg, 'running': bool(_active_searches.get(user_id))})}\n\n"
                sent_count += 1
            if not _active_searches.get(user_id) and sent_count >= len(logs) and sent_count > 0:
                yield f"data: {json.dumps({'log': 'done', 'running': False})}\n\n"
                is_running = False
                break
            await asyncio.sleep(0.8)

    return StreamingResponse(event_stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/status/{user_id}")
async def get_search_status(user_id: str):
    running = bool(_active_searches.get(user_id))
    logs = _search_logs.get(user_id, [])
    return {
        "success": True,
        "data": {
            "running": running,
            "logs": logs[-20:],   # last 20 lines
            "latest": logs[-1] if logs else None,
        }
    }


@router.get("/suggestions/{user_id}")
async def get_job_suggestions(user_id: str):
    """
    Personalized search suggestions based on the user's parsed resume.
    Uses AsyncOpenAI (non-blocking).
    """
    from app.repositories.profile_repo import get_profile
    from app.services.openai_service import get_openai_client

    GENERIC = [
        "Software Engineer Intern India",
        "Data Analyst Fresher Bangalore",
        "Frontend Developer Internship Remote",
        "Python Developer Fresher India",
        "Machine Learning Intern India",
        "Business Analyst Fresher Mumbai",
    ]
    try:
        profile = await get_profile(user_id)
        if not profile:
            return {"success": True, "data": {"suggestions": GENERIC, "personalized": False}}

        extracted = profile.get("extracted_json") or {}
        skills = extracted.get("skills", [])[:12]
        experience = extracted.get("experience", [])
        education = extracted.get("education", [])
        skill_str = ", ".join(skills) if skills else "general skills"
        exp_str = "; ".join(str(e) for e in experience[:2]) if experience else "fresher"
        edu_str = str(education[0]) if education else ""

        prompt = (
            f"Based on this candidate's profile, generate exactly 6 targeted Google Jobs search queries.\n"
            f"Skills: {skill_str}\nExperience: {exp_str}\nEducation: {edu_str}\n\n"
            f"Rules: 4-6 words each, mix internship + full-time, include Indian cities or Remote, "
            f"match the candidate's actual skills, realistic for fresher/student.\n"
            f"Return ONLY a JSON array of 6 strings. Example: [\"Data Analyst Intern Mumbai\", ...]"
        )

        # ← fixed: use async client with await
        client = get_openai_client()
        resp = await client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=200,
            temperature=0.7,
        )
        raw = resp.choices[0].message.content.strip()
        m = _re.search(r'\[.*?\]', raw, _re.DOTALL)
        if m:
            import json as _json
            suggestions = _json.loads(m.group())
            suggestions = [s for s in suggestions if isinstance(s, str)][:6]
            if len(suggestions) >= 3:
                return {"success": True, "data": {"suggestions": suggestions, "personalized": True}}
    except Exception as e:
        logger.warning("Suggestions error for %s: %s", user_id[:8], str(e))

    return {"success": True, "data": {"suggestions": GENERIC, "personalized": False}}


@router.get("/{user_id}")
async def get_jobs(user_id: str):
    jobs = await get_jobs_for_user(user_id)
    return {"success": True, "data": jobs}
