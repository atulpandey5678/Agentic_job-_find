import logging
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from app.repositories.match_repo import get_matches_for_user
from app.models.schemas import ExportRow
from app.services.export_service import export_csv, export_excel

router = APIRouter(prefix="/export", tags=["Export"])
logger = logging.getLogger(__name__)


async def _build_rows(user_id: str) -> list[ExportRow]:
    matches = await get_matches_for_user(user_id)
    rows = []
    for m in matches:
        job = m.get("jobs") or {}
        contacts = m.get("contacts") or []
        contact = contacts[0] if contacts else {}
        rows.append(ExportRow(
            company=job.get("company_name"),
            job_title=job.get("job_title"),
            location=job.get("location"),
            match_score=m.get("score", 0),
            matched_skills=", ".join(m.get("matched_skills", [])),
            missing_skills=", ".join(m.get("missing_skills", [])),
            contact_email=contact.get("email"),
            source=job.get("source"),
            job_url=job.get("job_url"),
        ))
    return rows


@router.get("/csv/{user_id}")
async def download_csv(user_id: str):
    rows = await _build_rows(user_id)
    if not rows:
        raise HTTPException(status_code=404, detail="No results to export")
    
    csv_bytes = export_csv(rows)
    return Response(
        content=csv_bytes,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=job_matches.csv"},
    )


@router.get("/excel/{user_id}")
async def download_excel(user_id: str):
    rows = await _build_rows(user_id)
    if not rows:
        raise HTTPException(status_code=404, detail="No results to export")
    
    xlsx_bytes = export_excel(rows)
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=job_matches.xlsx"},
    )
