export interface MatchResult {
  job_id: string;
  company_name: string | null;
  job_title: string | null;
  location: string | null;
  job_url: string | null;
  source: string | null;
  score: number;
  matched_skills: string[];
  missing_skills: string[];
  contact_email: string | null;
  contact_source: string | null;
  contact_confidence: string | null;
  // Job Acquisition Engine V2 fields
  contact_type?: string | null;
  contact_score?: number | null;
  ats_type?: string | null;
  ats_url?: string | null;
  ats_available?: boolean;
  apply_method?: string | null;
}

export interface Profile {
  id: string;
  user_id: string;
  resume_filename: string;
  resume_text: string;
  extracted_json: {
    skills: string[];
    projects: string[];
    education: string[];
    experience: string[];
  } | null;
  created_at: string;
}

export interface Job {
  id: string;
  company_name: string | null;
  job_title: string | null;
  location: string | null;
  job_url: string | null;
  job_description: string | null;
  source: string | null;
  created_at: string;
}
