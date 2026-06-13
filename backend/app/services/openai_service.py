import logging
import json
from typing import Optional
from openai import AsyncOpenAI
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from app.config import get_settings
from app.models.schemas import ResumeExtracted, JobRequirements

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
