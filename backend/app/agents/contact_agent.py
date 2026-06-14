"""
Contact Agent v3 — discovers HR emails for ALL saved jobs.
Exposes per-company progress via state_fn and log_fn callbacks
so the frontend can show live per-company status.
"""
import logging
from typing import List, Callable, Optional
from app.repositories.job_repo import get_jobs_for_user
from app.repositories.match_repo import save_contact, get_contact_for_job
from app.services.scraper_service import scrape_company_email, get_email_confidence
from app.services.scraper_service_v2 import discover_contacts
from app.services.contact_classifier import best_contact

logger = logging.getLogger(__name__)


async def run_contact_discovery(
    user_id: str,
    min_score: float = 0.0,
    state_fn: Optional[Callable] = None,   # state_fn(running=, total=, done=, found=, ...)
    log_fn: Optional[Callable] = None,     # log_fn(company, status, email="")
) -> List[dict]:

    def state(**kw):
        logger.debug("[ContactAgent] state %s", kw)
        if state_fn:
            state_fn(**kw)

    def log_company(company: str, status: str, email: str = ""):
        logger.info("[ContactAgent] %s → %s %s", company, status, email)
        if log_fn:
            log_fn(company, status, email)

    jobs = await get_jobs_for_user(user_id)
    if not jobs:
        state(running=False, total=0, done=0)
        return []

    total = len(jobs)
    state(total=total, done=0, found=0, not_found=0, skipped=0, running=True)
    logger.info("[ContactAgent] Starting for %d jobs (user %s)", total, user_id[:8])

    discovered = []
    found_count = 0
    not_found_count = 0
    skipped_count = 0

    for idx, job in enumerate(jobs):
        job_id = job.get("id")
        if not job_id:
            continue

        company_name = (job.get("company_name") or "").strip()
        company_url = (job.get("company_url") or "").strip()

        if not company_name:
            continue

        # Check already cached
        existing = await get_contact_for_job(job_id)
        if existing and existing.get("email"):
            skipped_count += 1
            done = idx + 1
            log_company(company_name, "skipped", existing["email"])
            state(done=done, skipped=skipped_count, current_company="")
            continue

        # Mark as searching
        state(current_company=company_name)
        log_company(company_name, "searching")

        try:
            contacts = await discover_contacts(
                company_name=company_name,
                company_url=company_url,
            )
            best = best_contact(contacts)
            done = idx + 1
            if best and best.email:
                contact = await save_contact(
                    job_id=job_id,
                    email=best.email,
                    source=best.contact_type or "Company Website",
                    confidence=get_email_confidence(best.email),
                    contact_type=best.contact_type,
                    contact_score=best.contact_score,
                    source_url=best.source_url,
                    page_title=best.page_title,
                )
                discovered.append(contact)
                found_count += 1
                log_company(company_name, "found", best.email)
                state(done=done, found=found_count, current_company="")
            else:
                not_found_count += 1
                log_company(company_name, "not_found")
                state(done=done, not_found=not_found_count, current_company="")

        except Exception as e:
            logger.error("Contact discovery failed for %s: %s", company_name, str(e))
            not_found_count += 1
            done = idx + 1
            log_company(company_name, "not_found")
            state(done=done, not_found=not_found_count, current_company="")

    state(running=False, current_company="",
          done=total, found=found_count,
          not_found=not_found_count, skipped=skipped_count)
    logger.info("[ContactAgent] Done — found=%d not_found=%d skipped=%d",
                found_count, not_found_count, skipped_count)
    return discovered
