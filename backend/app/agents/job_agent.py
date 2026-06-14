import logging
import asyncio
from typing import List, Callable, Optional
from app.services.openai_service import generate_search_queries, extract_job_requirements
from app.services.scraper_service import scrape_job_listings
from app.repositories.job_repo import save_job, save_job_requirements, get_jobs_for_user

logger = logging.getLogger(__name__)


def opportunity_key(company_name: str, job_title: str) -> str:
    """Canonical dedup key: 'company|title' trimmed and lowercased."""
    c = (company_name or "").strip().lower()
    t = (job_title or "").strip().lower()
    return f"{c}|{t}"


def dedup_opportunities(opportunities: list[dict]) -> list[dict]:
    """Retain exactly one opportunity per (company_name, job_title) key, keeping first occurrence."""
    seen = set()
    result = []
    for opp in opportunities:
        key = opportunity_key(opp.get("company_name", ""), opp.get("job_title", ""))
        if key not in seen:
            seen.add(key)
            result.append(opp)
    return result


MAX_CONCURRENT_SEARCHES = 3


def normalize_opportunity(raw: dict) -> dict:
    """Normalize a raw search record into an Opportunity, preserving all fields."""
    return {
        "company_name": raw.get("company_name", ""),
        "job_title": raw.get("job_title", ""),
        "location": raw.get("location", ""),
        "job_description": raw.get("job_description", ""),
        "job_url": raw.get("job_url", ""),
        "company_url": raw.get("company_url", ""),
        "source": raw.get("source", "Google Jobs"),
    }


async def _search_all_intents(intents, log_fn=None):
    """
    Run searches for all intents concurrently under a semaphore.
    Returns (all_opportunities, failed_intents).
    A failed intent never aborts the others.
    """
    from app.services.scraper_service import scrape_job_listings

    def log(msg):
        if log_fn:
            log_fn(msg)

    semaphore = asyncio.Semaphore(MAX_CONCURRENT_SEARCHES)
    all_opportunities = []
    failed_intents = []

    async def search_one(intent):
        async with semaphore:
            try:
                log(f"Searching: {intent}")
                jobs = await scrape_job_listings(intent, log_fn=log_fn)
                return (intent, jobs, None)
            except Exception as e:
                logger.error("Search failed for intent '%s': %s", intent, str(e))
                return (intent, [], str(e))

    results = await asyncio.gather(*[search_one(i) for i in intents])

    for intent, jobs, error in results:
        if error:
            failed_intents.append(intent)
        else:
            for raw in jobs:
                all_opportunities.append(normalize_opportunity(raw))

    return all_opportunities, failed_intents


async def run_job_search(
    user_id: str,
    query: Optional[str] = None,
    log_fn: Optional[Callable[[str], None]] = None,
) -> List[dict]:
    """
    Multi-Query Job Discovery Engine (V2).
    1. Load persisted Search_Intents (expanded resume roles); fall back to `query`.
    2. Search all intents concurrently (bounded by MAX_CONCURRENT_SEARCHES).
    3. Deduplicate by (company, title).
    4. Detect ATS per opportunity.
    5. Persist opportunities with ATS info + extracted requirements.
    """
    from app.repositories.profile_repo import get_search_intents
    from app.services.ats_detector import detect_ats

    def log(msg: str):
        logger.info("[JobAgent] %s", msg)
        if log_fn:
            log_fn(msg)

    # ── Step 1: Build the list of Search_Intents ──
    intents = await get_search_intents(user_id)
    if query and query.strip():
        # A manual query is a strong signal — put it first, keep expanded roles too
        intents = [query.strip()] + [i for i in intents if i.lower() != query.strip().lower()]
    if not intents:
        # No expanded roles and no manual query — fall back to generated variants
        if query:
            intents = await generate_search_queries(query)
        else:
            log("No search intents available. Upload a resume or enter a query.")
            return []

    log(f"Searching {len(intents)} role intents in parallel...")

    # ── Step 2: Search all intents concurrently ──
    all_raw, failed = await _search_all_intents(intents, log_fn=log)
    if failed:
        log(f"{len(failed)} intent(s) failed: {', '.join(failed[:3])}")

    # ── Step 3: Deduplicate ──
    unique_jobs = dedup_opportunities(all_raw)
    log(f"Found {len(all_raw)} listings → {len(unique_jobs)} unique opportunities")

    if not unique_jobs:
        log("No jobs found across all role intents. Try a different resume or query.")
        return []

    # ── Steps 4 & 5: Detect ATS + persist ──
    cap = min(len(unique_jobs), 30)
    log(f"Saving {cap} opportunities with ATS detection + AI requirements...")

    saved_jobs = []
    for idx, job_data in enumerate(unique_jobs[:cap], 1):
        try:
            # ATS detection (Module 3)
            ats = detect_ats(job_data.get("job_url", ""), job_data.get("company_url", ""))
            ats_type = ats["ats_type"] if ats else None
            ats_url = ats["ats_url"] if ats else None

            saved = await save_job(user_id, {
                "company_name": job_data.get("company_name"),
                "job_title": job_data.get("job_title"),
                "location": job_data.get("location"),
                "job_url": job_data.get("job_url"),
                "job_description": job_data.get("job_description"),
                "source": job_data.get("source", "Google Jobs"),
                "company_url": job_data.get("company_url", ""),
                "ats_type": ats_type,
                "ats_url": ats_url,
            })

            if job_data.get("job_description"):
                try:
                    requirements = await extract_job_requirements(job_data["job_description"])
                    await save_job_requirements(saved["id"], requirements)
                except Exception as e:
                    logger.warning("Could not extract requirements for %s: %s", saved.get("id"), str(e))

            saved_jobs.append(saved)
            company = job_data.get("company_name", "Unknown")
            title = job_data.get("job_title", "Unknown")
            ats_note = f" [ATS: {ats_type}]" if ats_type else ""
            log(f"Saved [{idx}/{cap}]: {title} @ {company}{ats_note}")

        except Exception as e:
            logger.error("Failed to save job: %s", str(e))

    ats_count = sum(1 for j in saved_jobs if j.get("ats_type"))
    log(f"Done! {len(saved_jobs)} opportunities saved ({ats_count} with direct ATS apply). Go to Dashboard → Run Match.")
    return saved_jobs
