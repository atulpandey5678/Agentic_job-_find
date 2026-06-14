import logging
import json
from typing import Optional
from openai import AsyncOpenAI
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from app.config import get_settings
from app.models.schemas import ResumeExtracted, JobRequirements, RoleExpansionResult

logger = logging.getLogger(__name__)
settings = get_settings()

_client: Optional[AsyncOpenAI] = None


def get_openai_client() -> AsyncOpenAI:
    global _client
    if _client is None:
        _client = AsyncOpenAI(api_key=settings.openai_api_key)
    return _client


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type(Exception),
)
async def extract_resume(resume_text: str) -> ResumeExtracted:
    client = get_openai_client()
    prompt = """You are a resume parser. Extract structured information from the resume text below.
    
Return a JSON object with these exact keys:
- skills: array of technical and soft skills
- projects: array of project names/descriptions
- education: array of degrees/institutions
- experience: array of job titles/companies

Resume:
""" + resume_text

    response = await client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0,
    )
    
    raw = json.loads(response.choices[0].message.content)
    return ResumeExtracted(
        skills=raw.get("skills", []),
        projects=raw.get("projects", []),
        education=raw.get("education", []),
        experience=raw.get("experience", []),
    )


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type(Exception),
)
async def extract_job_requirements(job_description: str) -> JobRequirements:
    client = get_openai_client()
    prompt = """You are a job description parser. Extract structured information from the job posting below.

Return a JSON object with these exact keys:
- role: the job title/role name (string)
- skills: array of required technical skills
- location: job location (string, use "Remote" if remote)

Job Description:
""" + job_description

    response = await client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0,
    )
    
    raw = json.loads(response.choices[0].message.content)
    return JobRequirements(
        role=raw.get("role", ""),
        skills=raw.get("skills", []),
        location=raw.get("location", ""),
    )


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type(Exception),
)
async def get_embedding(text: str) -> list[float]:
    client = get_openai_client()
    response = await client.embeddings.create(
        model="text-embedding-3-large",
        input=text[:8000],
    )
    return response.data[0].embedding


async def generate_search_queries(user_query: str) -> list[str]:
    client = get_openai_client()
    prompt = f"""Generate 5 specific job search queries for Google Jobs based on this intent: "{user_query}"
    
Return a JSON object with key "queries" containing an array of 5 search strings.
Make queries specific, varied, and suitable for Google Jobs.
Example: ["Data Analyst Internship Mumbai", "Junior Data Analyst India Remote", ...]"""

    response = await client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0.3,
    )
    
    raw = json.loads(response.choices[0].message.content)
    return raw.get("queries", [user_query])


def dedup_search_intents(intents: list[str]) -> list[str]:
    """Case-insensitive, whitespace-trimmed dedup preserving order. Drops empty strings."""
    seen = set()
    result = []
    for intent in intents:
        if not intent:
            continue
        cleaned = intent.strip()
        if not cleaned:
            continue
        key = cleaned.lower()
        if key not in seen:
            seen.add(key)
            result.append(cleaned)
    return result


def has_usable_resume_content(extracted: ResumeExtracted) -> bool:
    """True if the resume has at least one non-empty skill or experience entry."""
    skills = [s for s in (extracted.skills or []) if s and s.strip()]
    experience = [e for e in (extracted.experience or []) if e and str(e).strip()]
    return bool(skills or experience)


async def expand_resume_roles(extracted: ResumeExtracted) -> RoleExpansionResult:
    """
    Generate 8-10 distinct role-title Search_Intents from a parsed resume.
    Falls back gracefully on errors. Returns error result if resume is empty.
    """
    if not has_usable_resume_content(extracted):
        return RoleExpansionResult(search_intents=[], error="Resume has no extractable skills or experience.")

    skills = ", ".join((extracted.skills or [])[:15]) or "general skills"
    experience = "; ".join(str(e) for e in (extracted.experience or [])[:3]) or "fresher"
    education = "; ".join(str(e) for e in (extracted.education or [])[:2])

    prompt = (
        f"You are a job search strategist. Based on this candidate's resume, generate 8-10 "
        f"distinct job ROLE TITLES they should search for (to maximize relevant opportunities).\n\n"
        f"Skills: {skills}\nExperience: {experience}\nEducation: {education}\n\n"
        f"Rules:\n"
        f"- Generate role TITLES only (e.g. 'Data Analyst Intern', 'Business Analyst Intern'), NOT full search queries with locations.\n"
        f"- Include closely related roles the candidate qualifies for (lateral + junior variations).\n"
        f"- Mix intern and entry-level/junior titles appropriate to the resume.\n"
        f"- Each title 2-5 words. No duplicates.\n"
        f"Return ONLY a JSON object: {{\"roles\": [\"Role 1\", \"Role 2\", ...]}}"
    )

    try:
        client = get_openai_client()
        resp = await client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.5,
            max_tokens=300,
        )
        raw = json.loads(resp.choices[0].message.content)
        roles = raw.get("roles", [])
        roles = [r for r in roles if isinstance(r, str)]
        intents = dedup_search_intents(roles)

        # Enforce 8-10 cap
        intents = intents[:10]

        # Fallback: ensure at least one intent (retain primary role from experience/skills)
        if len(intents) < 1:
            primary = (extracted.experience or [None])[0] or (extracted.skills or ["Intern"])[0]
            intents = dedup_search_intents([str(primary)])

        return RoleExpansionResult(search_intents=intents, error=None)
    except Exception as e:
        logger.warning("Role expansion failed: %s", str(e))
        # Fallback to a primary role so discovery is not blocked
        primary = ""
        if extracted.experience:
            primary = str(extracted.experience[0])
        elif extracted.skills:
            primary = f"{extracted.skills[0]} Intern"
        else:
            primary = "Intern"
        return RoleExpansionResult(search_intents=dedup_search_intents([primary]), error=None)
