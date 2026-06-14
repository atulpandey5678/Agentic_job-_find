from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
import uuid


# ─── Resume ────────────────────────────────────────────────────────────────────

class ResumeExtracted(BaseModel):
    skills: List[str] = []
    projects: List[str] = []
    education: List[str] = []
    experience: List[str] = []


class ProfileOut(BaseModel):
    id: str
    user_id: str
    resume_filename: str
    resume_text: str
    extracted_json: Optional[ResumeExtracted] = None
    created_at: datetime


# ─── Jobs ──────────────────────────────────────────────────────────────────────

class JobSearchRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=200)
    user_id: str


class JobRequirements(BaseModel):
    role: str = ""
    skills: List[str] = []
    location: str = ""


class JobOut(BaseModel):
    id: str
    company_name: Optional[str]
    job_title: Optional[str]
    location: Optional[str]
    job_url: Optional[str]
    job_description: Optional[str]
    source: Optional[str]
    created_at: datetime
    company_url: Optional[str] = None
    ats_type: Optional[str] = None
    ats_url: Optional[str] = None


# ─── Match ─────────────────────────────────────────────────────────────────────

class MatchRunRequest(BaseModel):
    user_id: str


class MatchResult(BaseModel):
    job_id: str
    company_name: Optional[str]
    job_title: Optional[str]
    location: Optional[str]
    job_url: Optional[str]
    score: float
    matched_skills: List[str] = []
    missing_skills: List[str] = []
    contact_email: Optional[str] = None
    contact_source: Optional[str] = None


# ─── Contacts ──────────────────────────────────────────────────────────────────

class ContactDiscoverRequest(BaseModel):
    user_id: str
    min_score: float = 0.0   # 0 = discover for ALL saved jobs


class ContactOut(BaseModel):
    id: str
    job_id: str
    email: str
    source: str
    confidence: str
    contact_type: Optional[str] = None
    contact_score: Optional[int] = None
    source_url: Optional[str] = None
    page_title: Optional[str] = None


# ─── Export ────────────────────────────────────────────────────────────────────

class ExportRow(BaseModel):
    company: Optional[str]
    job_title: Optional[str]
    location: Optional[str]
    match_score: float
    matched_skills: str
    missing_skills: str
    contact_email: Optional[str]
    source: Optional[str]
    job_url: Optional[str]


# ─── API Response ──────────────────────────────────────────────────────────────

class ApiResponse(BaseModel):
    success: bool
    message: str
    data: Optional[dict] = None


# ─── Job Acquisition Engine V2 ──────────────────────────────────────────────────

class RoleExpansionResult(BaseModel):
    search_intents: List[str] = []
    error: Optional[str] = None


class StructuredContact(BaseModel):
    email: str
    source_url: str = ""
    page_title: str = ""
    contact_type: str = "General Contact"
    contact_score: int = 0


class ATSInfo(BaseModel):
    ats_type: Optional[str] = None
    ats_url: Optional[str] = None


class SmartApplyThresholds(BaseModel):
    similarity_threshold: int = 70
    contact_threshold: int = 70


class SmartApplyRequest(BaseModel):
    user_id: str
    similarity_threshold: int = 70
    contact_threshold: int = 70


class SmartApplyEligibleItem(BaseModel):
    job_id: str
    company_name: Optional[str] = None
    job_title: Optional[str] = None
    similarity_score: float = 0.0
    contact_email: Optional[str] = None
    contact_type: Optional[str] = None
    contact_score: Optional[int] = None
    ats_available: bool = False
    ats_type: Optional[str] = None
    apply_method: str = "Email"
