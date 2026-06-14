-- Job Acquisition Engine V2 — Additive Schema Migration
-- Run this in the Supabase SQL Editor. All columns are additive/nullable.

-- jobs: ATS detection + company website
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS ats_type   TEXT;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS ats_url    TEXT;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS company_url TEXT;

-- contacts: structured contact discovery + quality ranking
ALTER TABLE contacts ADD COLUMN IF NOT EXISTS contact_type  TEXT;
ALTER TABLE contacts ADD COLUMN IF NOT EXISTS contact_score INT;
ALTER TABLE contacts ADD COLUMN IF NOT EXISTS source_url    TEXT;
ALTER TABLE contacts ADD COLUMN IF NOT EXISTS page_title    TEXT;

-- profiles: persisted expanded role titles (Search_Intents)
ALTER TABLE profiles ADD COLUMN IF NOT EXISTS search_intents TEXT[];

-- Helpful indexes for eligibility queries
CREATE INDEX IF NOT EXISTS idx_jobs_ats_type ON jobs (ats_type);
CREATE INDEX IF NOT EXISTS idx_contacts_score ON contacts (contact_score);
