# CareerAI — AI-Powered Job Discovery & Auto-Apply Platform

> Upload your resume → AI finds matching jobs → auto-sends personalized applications to HR

## Features

- **AI Resume Parsing** — GPT-4o extracts skills, projects, education, and experience from your PDF resume
- **Google Jobs Search** — SerpAPI integration with Playwright fallback for comprehensive job discovery
- **AI Match Engine** — 70% semantic similarity + 30% skill overlap scoring to rank jobs by fit
- **HR Email Discovery** — Footer-targeted web scraping with Playwright to find hiring contacts
- **One-Click Apply & Bulk Apply All** — Personalized Gmail SMTP emails sent directly to HR
- **Reply Tracking** — IMAP inbox scan detects HR responses and updates application status
- **Export** — Download your job data as CSV or Excel
- **Real-time Progress Panels** — Live status updates for all background operations

## Tech Stack

| Layer | Technologies |
|-------|-------------|
| Frontend | Next.js 16, React 19, TypeScript, Tailwind CSS v4 |
| Backend | Python FastAPI, OpenAI GPT-4o, Supabase PostgreSQL |
| External APIs | SerpAPI (Google Jobs), Gmail SMTP/IMAP |

## Prerequisites

- Node.js 18+
- Python 3.11+
- Supabase account (free tier works)
- OpenAI API key
- SerpAPI key (optional but recommended for reliable job search)

## Quick Start

### 1. Clone the repository

```bash
git clone https://github.com/your-username/CareerAI.git
cd CareerAI
```

### 2. Backend setup

```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
cp .env.example .env
# Edit .env with your actual keys
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend setup

```bash
cd frontend
npm install
cp .env.example .env.local
# Edit .env.local with your actual keys
npm run dev
```

The app will be running at:
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs

## Environment Variables

### Backend (`backend/.env`)

See `backend/.env.example` for all required variables:

| Variable | Description |
|----------|-------------|
| `OPENAI_API_KEY` | OpenAI API key for GPT-4o |
| `SUPABASE_URL` | Your Supabase project URL |
| `SUPABASE_ANON_KEY` | Supabase anonymous/public key |
| `SUPABASE_SERVICE_ROLE_KEY` | Supabase service role key (server-side) |
| `SERPAPI_KEY` | SerpAPI key for Google Jobs search (optional) |
| `FRONTEND_URL` | Frontend origin for CORS (default: http://localhost:3000) |

### Frontend (`frontend/.env.local`)

See `frontend/.env.example` for all required variables:

| Variable | Description |
|----------|-------------|
| `NEXT_PUBLIC_SUPABASE_URL` | Your Supabase project URL |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Supabase anonymous/public key |
| `NEXT_PUBLIC_BACKEND_URL` | Backend API URL (default: http://localhost:8000) |

## Database Setup

1. Create a new project on [Supabase](https://supabase.com)
2. Go to the SQL Editor in your Supabase dashboard
3. Run the SQL from `supabase/schema.sql` to create all required tables
4. Enable Authentication in your Supabase project (Email/Password provider)

## Project Structure

```
CareerAI/
├── backend/
│   ├── app/
│   │   ├── agents/        # AI agents (resume, job, match, contact)
│   │   ├── models/        # Pydantic schemas
│   │   ├── repositories/  # Database access layer
│   │   ├── routers/       # API route handlers
│   │   ├── services/      # Business logic (email, scraping, PDF, etc.)
│   │   ├── config.py      # Settings & environment config
│   │   └── main.py        # FastAPI app entry point
│   ├── requirements.txt
│   └── Procfile           # Deployment (Railway/Render)
├── frontend/
│   ├── src/
│   │   ├── app/           # Next.js App Router pages
│   │   ├── components/    # React UI components
│   │   └── lib/           # Utilities & Supabase client
│   └── package.json
├── supabase/
│   └── schema.sql         # Database schema & RLS policies
└── README.md
```

## Deployment

The backend includes a `Procfile` for one-click deployment to Railway or Render:

```
web: uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}
```

For the frontend, deploy to Vercel with the `frontend/` directory as the root.

## License

MIT
