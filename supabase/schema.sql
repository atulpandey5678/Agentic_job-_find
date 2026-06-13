-- CareerAI Database Schema
-- Run this in Supabase SQL Editor to set up the required tables

-- User profiles (parsed resumes)
CREATE TABLE IF NOT EXISTS profiles (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  resume_filename TEXT NOT NULL,
  resume_text TEXT NOT NULL,
  extracted_json JSONB,
  created_at TIMESTAMPTZ DEFAULT now(),
  UNIQUE(user_id)
);

-- Skills extracted from resume
CREATE TABLE IF NOT EXISTS skills (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  profile_id UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  skill TEXT NOT NULL,
  created_at TIMESTAMPTZ DEFAULT now()
);

-- Jobs found via Google Jobs search
CREATE TABLE IF NOT EXISTS jobs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  company_name TEXT,
  job_title TEXT,
  location TEXT,
  job_url TEXT,
  job_description TEXT,
  source TEXT DEFAULT 'Google Jobs',
  company_url TEXT,
  created_at TIMESTAMPTZ DEFAULT now()
);

-- Job requirements extracted by AI
CREATE TABLE IF NOT EXISTS job_requirements (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  role TEXT,
  required_skills TEXT[],
  location TEXT,
  created_at TIMESTAMPTZ DEFAULT now(),
  UNIQUE(job_id)
);

-- Resume-to-job match scores
CREATE TABLE IF NOT EXISTS job_matches (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  score FLOAT NOT NULL DEFAULT 0,
  matched_skills TEXT[] DEFAULT '{}',
  missing_skills TEXT[] DEFAULT '{}',
  created_at TIMESTAMPTZ DEFAULT now(),
  UNIQUE(user_id, job_id)
);

-- HR contacts discovered for jobs
CREATE TABLE IF NOT EXISTS contacts (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  email TEXT NOT NULL,
  source TEXT DEFAULT 'Company Website',
  confidence TEXT DEFAULT 'Medium',
  created_at TIMESTAMPTZ DEFAULT now(),
  UNIQUE(job_id)
);

-- Email settings (Gmail credentials + template)
CREATE TABLE IF NOT EXISTS email_settings (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  gmail_address TEXT NOT NULL,
  app_password TEXT NOT NULL,
  your_name TEXT DEFAULT '',
  subject_template TEXT DEFAULT 'Application for {{job_title}} at {{company}}',
  body_template TEXT DEFAULT '',
  created_at TIMESTAMPTZ DEFAULT now(),
  UNIQUE(user_id)
);

-- Email attachments (resume PDF, cover letter, etc.)
CREATE TABLE IF NOT EXISTS email_attachments (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  filename TEXT NOT NULL,
  content_b64 TEXT NOT NULL,
  mime_type TEXT DEFAULT 'application/octet-stream',
  created_at TIMESTAMPTZ DEFAULT now()
);

-- Application tracking (sent emails)
CREATE TABLE IF NOT EXISTS applications (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  to_email TEXT NOT NULL,
  subject TEXT,
  sent_at TIMESTAMPTZ DEFAULT now(),
  reply_status TEXT,
  replied_at TEXT,
  reply_subject TEXT,
  reply_snippet TEXT
);

-- Enable Row Level Security
ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE skills ENABLE ROW LEVEL SECURITY;
ALTER TABLE jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE job_requirements ENABLE ROW LEVEL SECURITY;
ALTER TABLE job_matches ENABLE ROW LEVEL SECURITY;
ALTER TABLE contacts ENABLE ROW LEVEL SECURITY;
ALTER TABLE email_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE email_attachments ENABLE ROW LEVEL SECURITY;
ALTER TABLE applications ENABLE ROW LEVEL SECURITY;

-- RLS Policies (users can only access their own data)
CREATE POLICY "Users can manage own profiles" ON profiles FOR ALL USING (user_id = auth.uid());
CREATE POLICY "Users can manage own skills" ON skills FOR ALL USING (profile_id IN (SELECT id FROM profiles WHERE user_id = auth.uid()));
CREATE POLICY "Users can manage own jobs" ON jobs FOR ALL USING (user_id = auth.uid());
CREATE POLICY "Users can manage own job_requirements" ON job_requirements FOR ALL USING (job_id IN (SELECT id FROM jobs WHERE user_id = auth.uid()));
CREATE POLICY "Users can manage own matches" ON job_matches FOR ALL USING (user_id = auth.uid());
CREATE POLICY "Users can manage own contacts" ON contacts FOR ALL USING (job_id IN (SELECT id FROM jobs WHERE user_id = auth.uid()));
CREATE POLICY "Users can manage own email_settings" ON email_settings FOR ALL USING (user_id = auth.uid());
CREATE POLICY "Users can manage own attachments" ON email_attachments FOR ALL USING (user_id = auth.uid());
CREATE POLICY "Users can manage own applications" ON applications FOR ALL USING (user_id = auth.uid());
