import logging
import numpy as np
from typing import List, Tuple
from app.services.openai_service import get_embedding
from app.repositories.profile_repo import get_profile, get_resume_skills
from app.repositories.job_repo import get_jobs_for_user, get_job_with_requirements
from app.repositories.match_repo import save_match, get_matches_for_user

logger = logging.getLogger(__name__)

EMBEDDING_WEIGHT = 0.70
SKILL_WEIGHT = 0.30


def cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    a = np.array(vec_a, dtype=np.float32)
    b = np.array(vec_b, dtype=np.float32)
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return float(np.dot(a, b) / (norm_a * norm_b))


def compute_skill_overlap(resume_skills: List[str], job_skills: List[str]) -> Tuple[float, List[str], List[str]]:
    resume_set = {s.lower().strip() for s in resume_skills}
    job_set = {s.lower().strip() for s in job_skills}
    
    if not job_set:
        return 0.5, [], []
    
    matched = list(resume_set & job_set)
    missing = list(job_set - resume_set)
    overlap = len(matched) / len(job_set)
    
    return overlap, matched, missing


async def run_match_engine(user_id: str) -> List[dict]:
    logger.info("Running match engine for user %s", user_id)
    
    profile = await get_profile(user_id)
    if not profile:
        raise ValueError("No profile found for user")
    
    resume_skills = await get_resume_skills(profile["id"])
    resume_text = profile.get("resume_text", "")
    
    logger.info("Getting resume embedding...")
    resume_embedding = await get_embedding(resume_text)
    
    jobs = await get_jobs_for_user(user_id)
    logger.info("Matching against %d jobs", len(jobs))
    
    results = []
    for job in jobs:
        try:
            job_detail = await get_job_with_requirements(job["id"])
            if not job_detail:
                continue
            
            job_desc = job_detail.get("job_description") or ""
            job_skills: List[str] = []
            
            if job_detail.get("requirements") and job_detail["requirements"].get("required_skills"):
                job_skills = job_detail["requirements"]["required_skills"]
            
            embedding_score = 0.5
            if job_desc:
                job_embedding = await get_embedding(job_desc)
                raw_similarity = cosine_similarity(resume_embedding, job_embedding)
                embedding_score = (raw_similarity + 1) / 2
            
            skill_score, matched_skills, missing_skills = compute_skill_overlap(resume_skills, job_skills)
            
            final_score = (EMBEDDING_WEIGHT * embedding_score + SKILL_WEIGHT * skill_score) * 100
            final_score = min(100, max(0, final_score))
            
            match = await save_match(user_id, job["id"], final_score, matched_skills, missing_skills)
            results.append(match)
            
            logger.debug(
                "Job %s: embed=%.2f, skill=%.2f, final=%.1f",
                job.get("job_title"), embedding_score, skill_score, final_score
            )
        except Exception as e:
            logger.error("Match failed for job %s: %s", job.get("id"), str(e))
    
    logger.info("Match complete. %d matches saved.", len(results))
    return results
