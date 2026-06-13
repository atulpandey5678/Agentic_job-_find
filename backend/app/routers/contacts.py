import logging
from fastapi import APIRouter, BackgroundTasks
from app.models.schemas import ContactDiscoverRequest
from app.agents.contact_agent import run_contact_discovery
from app.repositories.match_repo import get_contact_for_job

router = APIRouter(prefix="/contacts", tags=["Contacts"])
logger = logging.getLogger(__name__)

# ─── Per-user discovery state ─────────────────────────────────────────────────
# Each entry: { running, total, done, found, not_found, skipped, log: [...] }
_discovery_state: dict = {}


def _init_state(user_id: str, total: int):
    _discovery_state[user_id] = {
        "running": True,
        "total": total,
        "done": 0,
        "found": 0,
        "not_found": 0,
        "skipped": 0,
        "current_company": "",
        "log": [],          # list of {"company", "status": "found"|"not_found"|"skipped"|"searching", "email": ""}
    }


def _update_state(user_id: str, **kwargs):
    s = _discovery_state.get(user_id)
    if s:
        s.update(kwargs)


def _add_log(user_id: str, company: str, status: str, email: str = ""):
    s = _discovery_state.get(user_id)
    if s:
        # Replace existing entry for same company, or append
        for entry in s["log"]:
            if entry["company"] == company:
                entry["status"] = status
                entry["email"] = email
                return
        s["log"].append({"company": company, "status": status, "email": email})


@router.post("/discover")
async def discover_contacts(request: ContactDiscoverRequest, background_tasks: BackgroundTasks):
    uid = request.user_id
    if _discovery_state.get(uid, {}).get("running"):
        return {"success": True, "message": "Contact discovery already running", "data": {"status": "running"}}

    # We don't know total yet — agent will update it
    _init_state(uid, total=0)

    async def run_and_clear():
        try:
            await run_contact_discovery(
                user_id=uid,
                min_score=request.min_score,
                state_fn=lambda **kw: _update_state(uid, **kw),
                log_fn=lambda company, status, email="": _add_log(uid, company, status, email),
            )
        except Exception as e:
            logger.error("Contact discovery failed for %s: %s", uid, str(e))
        finally:
            if uid in _discovery_state:
                _discovery_state[uid]["running"] = False
                _discovery_state[uid]["current_company"] = ""

    background_tasks.add_task(run_and_clear)
    return {"success": True, "message": "Contact discovery started", "data": {"status": "started"}}


@router.get("/status/{user_id}")
async def get_contact_status(user_id: str):
    """
    Rich status endpoint — returns:
      running, total, done, found, not_found, skipped,
      current_company, log (per-company results)
    """
    s = _discovery_state.get(user_id)
    if not s:
        return {"success": True, "data": {"running": False, "total": 0, "done": 0,
                                           "found": 0, "not_found": 0, "skipped": 0,
                                           "current_company": "", "log": []}}
    return {
        "success": True,
        "data": {
            "running": s["running"],
            "total": s["total"],
            "done": s["done"],
            "found": s["found"],
            "not_found": s["not_found"],
            "skipped": s["skipped"],
            "current_company": s.get("current_company", ""),
            "log": list(s["log"]),  # copy to avoid mutation issues
        }
    }


@router.get("/{job_id}")
async def get_job_contact(job_id: str):
    contact = await get_contact_for_job(job_id)
    if not contact:
        return {"success": True, "data": None}
    return {"success": True, "data": contact}
