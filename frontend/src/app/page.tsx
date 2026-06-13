"use client";
import Link from "next/link";
import { ArrowRight, Zap, Target, Mail, Download, ChevronRight } from "lucide-react";

const features = [
  {
    icon: "📄",
    title: "Smart Resume Parsing",
    desc: "Upload your PDF. AI extracts skills, projects, and experience in seconds.",
  },
  {
    icon: "🔍",
    title: "AI Job Discovery",
    desc: "Searches Google Jobs only for relevant opportunities.",
  },
  {
    icon: "🎯",
    title: "Resume/JD Score Engine",
    desc: "Hybrid scoring: resume/JD similarity plus skill overlap for precise fit.",
  },
  {
    icon: "📧",
    title: "HR Email Discovery",
    desc: "For top matches (80%+), finds publicly available HR/recruiting emails.",
  },
  {
    icon: "📊",
    title: "Smart Dashboard",
    desc: "Filter, sort, and search results. See matched & missing skills at a glance.",
  },
  {
    icon: "⬇️",
    title: "CSV & Excel Export",
    desc: "One-click export your filtered results to CSV or beautifully formatted Excel.",
  },
];

const steps = [
  { step: "01", title: "Upload Resume", desc: "Drop your PDF resume" },
  { step: "02", title: "Set Intent", desc: "Describe what you're looking for" },
  { step: "03", title: "AI Searches", desc: "Agent searches Google Jobs only" },
  { step: "04", title: "Get Matches", desc: "See your resume/JD score" },
];

export default function LandingPage() {
  return (
    <div className="grid-bg min-h-screen">
      {/* Nav */}
      <nav className="glass fixed top-0 left-0 right-0 z-50">
        <div style={{ maxWidth: 1200, margin: "0 auto", padding: "16px 24px", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <div style={{ width: 36, height: 36, borderRadius: 10, background: "var(--gradient-brand)", display: "flex", alignItems: "center", justifyContent: "center" }}>
              <Zap size={18} color="white" />
            </div>
            <span style={{ fontFamily: "Space Grotesk", fontWeight: 700, fontSize: 18, color: "var(--text-primary)" }}>CareerAI</span>
          </div>
          <div style={{ display: "flex", gap: 12 }}>
            <Link href="/login" style={{ color: "var(--text-secondary)", textDecoration: "none", padding: "8px 16px", fontSize: 14, fontWeight: 500, transition: "color 0.2s" }}>
              Sign In
            </Link>
            <Link href="/signup" className="btn-gradient" style={{ borderRadius: 8, padding: "8px 20px", fontSize: 14, textDecoration: "none", display: "inline-flex", alignItems: "center" }}>
              Get Started Free
            </Link>
          </div>
        </div>
      </nav>

      {/* Hero */}
      <section style={{ paddingTop: 140, paddingBottom: 100, textAlign: "center", position: "relative", overflow: "hidden" }}>
        <div style={{ position: "absolute", top: "20%", left: "50%", transform: "translateX(-50%)", width: 600, height: 600, background: "radial-gradient(circle, rgba(99,102,241,0.12) 0%, transparent 70%)", pointerEvents: "none" }} />
        
        <div style={{ maxWidth: 800, margin: "0 auto", padding: "0 24px", position: "relative" }} className="animate-fade-in">
          <div style={{ display: "inline-flex", alignItems: "center", gap: 8, background: "rgba(99,102,241,0.12)", border: "1px solid rgba(99,102,241,0.25)", borderRadius: 100, padding: "6px 16px", marginBottom: 24, fontSize: 13, color: "#818cf8" }}>
            <span style={{ width: 6, height: 6, background: "#22c55e", borderRadius: "50%", display: "inline-block" }} />
            AI-Powered Career Assistant for Students
          </div>
          
          <h1 style={{ fontSize: "clamp(2.5rem, 6vw, 4rem)", fontWeight: 800, lineHeight: 1.1, marginBottom: 24 }}>
            Discover Jobs That Actually{" "}
            <span className="glow-text">Match Your Skills</span>
          </h1>
          
          <p style={{ fontSize: 18, color: "var(--text-secondary)", lineHeight: 1.7, marginBottom: 40, maxWidth: 600, margin: "0 auto 40px" }}>
            Upload your resume. Let AI search Google Jobs, calculate your resume/JD score,
            and find public HR emails in minutes.
          </p>
          
          <div style={{ display: "flex", gap: 16, justifyContent: "center", flexWrap: "wrap" }}>
            <Link href="/signup" className="btn-gradient" style={{ padding: "14px 32px", fontSize: 16, borderRadius: 12, textDecoration: "none", display: "inline-flex", alignItems: "center", gap: 8 }}>
              Start Discovering Jobs <ArrowRight size={18} />
            </Link>
            <Link href="/login" style={{ padding: "14px 32px", fontSize: 16, borderRadius: 12, textDecoration: "none", background: "rgba(255,255,255,0.04)", border: "1px solid var(--border)", color: "var(--text-primary)", fontWeight: 500, display: "inline-flex", alignItems: "center", gap: 8, transition: "all 0.2s" }}>
              Sign In
            </Link>
          </div>
        </div>
      </section>

      {/* Stats */}
      <section style={{ padding: "40px 24px" }}>
        <div style={{ maxWidth: 800, margin: "0 auto", display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 24 }}>
          {[
            { value: "70%", label: "Embedding similarity in scoring" },
            { value: "80+", label: "Score to trigger contact discovery" },
            { value: "100%", label: "Real jobs, no fabricated emails" },
          ].map((stat) => (
            <div key={stat.label} className="glass-card" style={{ padding: 24, textAlign: "center" }}>
              <div style={{ fontSize: 32, fontWeight: 800, fontFamily: "Space Grotesk" }} className="glow-text">{stat.value}</div>
              <div style={{ fontSize: 13, color: "var(--text-secondary)", marginTop: 4 }}>{stat.label}</div>
            </div>
          ))}
        </div>
      </section>

      {/* How it works */}
      <section style={{ padding: "80px 24px" }}>
        <div style={{ maxWidth: 1100, margin: "0 auto" }}>
          <div style={{ textAlign: "center", marginBottom: 60 }}>
            <h2 style={{ fontSize: "2rem", fontWeight: 700, marginBottom: 12 }}>How It Works</h2>
            <p style={{ color: "var(--text-secondary)", fontSize: 16 }}>From resume to results in 4 simple steps</p>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 24 }}>
            {steps.map((s, i) => (
              <div key={s.step} style={{ display: "flex", alignItems: "flex-start", gap: 16 }}>
                <div className="glass-card" style={{ padding: "20px 24px", flex: 1, position: "relative" }}>
                  <div style={{ fontSize: 11, fontWeight: 700, color: "var(--accent-primary)", letterSpacing: "0.1em", marginBottom: 8 }}>STEP {s.step}</div>
                  <div style={{ fontSize: 16, fontWeight: 600, marginBottom: 6 }}>{s.title}</div>
                  <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>{s.desc}</div>
                </div>
                {i < steps.length - 1 && (
                  <div style={{ paddingTop: 28, color: "var(--text-muted)" }}><ChevronRight size={20} /></div>
                )}
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Features */}
      <section style={{ padding: "0 24px 80px" }}>
        <div style={{ maxWidth: 1100, margin: "0 auto" }}>
          <div style={{ textAlign: "center", marginBottom: 60 }}>
            <h2 style={{ fontSize: "2rem", fontWeight: 700, marginBottom: 12 }}>Everything You Need</h2>
            <p style={{ color: "var(--text-secondary)", fontSize: 16 }}>A complete career discovery toolkit, powered by AI</p>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", gap: 20 }}>
            {features.map((f) => (
              <div key={f.title} className="glass-card" style={{ padding: "24px 28px" }}>
                <div style={{ fontSize: 28, marginBottom: 12 }}>{f.icon}</div>
                <div style={{ fontSize: 15, fontWeight: 600, marginBottom: 8 }}>{f.title}</div>
                <div style={{ fontSize: 13, color: "var(--text-secondary)", lineHeight: 1.6 }}>{f.desc}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* CTA */}
      <section style={{ padding: "80px 24px" }}>
        <div style={{ maxWidth: 600, margin: "0 auto" }}>
          <div className="glass-card glow-border" style={{ padding: "60px 40px", textAlign: "center" }}>
            <h2 style={{ fontSize: "2rem", fontWeight: 700, marginBottom: 16 }}>
              Ready to Find Your <span className="glow-text">Dream Internship?</span>
            </h2>
            <p style={{ color: "var(--text-secondary)", marginBottom: 32, fontSize: 15 }}>
              Free to use. No credit card required. Start discovering jobs in under 2 minutes.
            </p>
            <Link href="/signup" className="btn-gradient" style={{ padding: "14px 36px", fontSize: 16, borderRadius: 12, textDecoration: "none", display: "inline-flex", alignItems: "center", gap: 8 }}>
              Get Started Free <ArrowRight size={18} />
            </Link>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer style={{ borderTop: "1px solid var(--border)", padding: "32px 24px", textAlign: "center" }}>
        <p style={{ color: "var(--text-muted)", fontSize: 13 }}>
          © 2025 CareerAI — Built for students, powered by OpenAI
        </p>
      </footer>
    </div>
  );
}
