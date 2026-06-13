import logging
import asyncio
from typing import List, Callable, Optional
from app.services.openai_service import generate_search_queries, extract_job_requirements
from app.services.scraper_service import scrape_job_listings
from app.repositories.job_repo import save_job, save_job_requirements, get_jobs_for_user

logger = logging.getLogger(__name__)


async def run_job_search(
    user_id: str,
    query: str,
    log_fn: Optional[Callable[[str], None]] = None,
) -> List[dict]:

    def log(msg: str):
        logger.info("[JobAgent] %s", msg)
        if log_fn:
            log_fn(msg)

    log(f"Generating Google Jobs search queries for: {query}")
    queries = await generate_search_queries(query)
    log(f"Generated {len(queries)} query variants")

    all_jobs = []
    seen_urls = set()

    for i, q in enumerate(queries[:3], 1):
        log(f"[{i}/3] Searching Google Jobs for: {q}")
        try:
            jobs = await scrape_job_listings(q, log_fn=log)
            new_count = 0
            for job in jobs:
                url = job.get("job_url", "")
                # Deduplicate by URL or by title+company if no URL
                key = url or f"{job.get('company_name')}|{job.get('job_title')}"
                if key and key not in seen_urls:
                    seen_urls.add(key)
                    all_jobs.append(job)
                    new_count += 1
            log(f"[{i}/3] Added {new_count} new unique listings (total: {len(all_jobs)})")
        except Exception as e:
            log(f"[{i}/3] Search failed: {str(e)[:80]}")
            logger.error("Search failed for query '%s': %s", q, str(e))

    if not all_jobs:
        log("No jobs found across all queries. Try a different search term.")
        return []

    log(f"Saving {min(len(all_jobs), 20)} jobs to database with AI-extracted requirements...")

    saved_jobs = []
    for idx, job_data in enumerate(all_jobs[:20], 1):
        try:
            # Include company_url so contact agent can find HR emails directly
            saved = await save_job(user_id, {
                "company_name": job_data.get("company_name"),
                "job_title": job_data.get("job_title"),
                "location": job_data.get("location"),
                "job_url": job_data.get("job_url"),
                "job_description": job_data.get("job_description"),
                "source": job_data.get("source", "Google Jobs"),
                "company_url": job_data.get("company_url", ""),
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
            log(f"Saved [{idx}/{min(len(all_jobs),20)}]: {title} @ {company}")

        except Exception as e:
            logger.error("Failed to save job: %s", str(e))

    log(f"Done! {len(saved_jobs)} Google Jobs listings saved. Go to Dashboard → Run Match.")
    return saved_jobs
