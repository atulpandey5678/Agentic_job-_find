"use client";
import { useEffect, useState, useCallback } from "react";
import { createClient } from "@/lib/supabase";
import { api } from "@/lib/api";
import { toast } from "sonner";
import type { Profile } from "@/types";
import {
  User, FileText, Zap, Briefcase, GraduationCap,
  Code2, Upload, Loader2, RefreshCw, ChevronRight,
  Calendar, CheckCircle,
} from "lucide-react";

function SkillGrid({ skills, color }: { skills: string[]; color: string }) {
  if (!skills || skills.length === 0)
    return <p style={{ color: "var(--text-muted)", fontSize: 13 }}>None extracted</p>;
  return (
    <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
      {skills.map((s, i) => (
        <span
          key={i}
          style={{
            padding: "4px 12px",
            borderRadius: 100,
            fontSize: 12,
            fontWeight: 500,
            background: color + "15",
            color,
            border: `1px solid ${color}30`,
          }}
        >
          {s}
        </span>
      ))}
    </div>
  );
}

function StatCard({ label, value, color, icon }: { label: string; value: number; color: string; icon: React.ReactNode }) {
  return (
    <div className="glass-card" style={{ padding: "18px 22px" }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 8 }}>
        <span style={{ fontSize: 12, color: "var(--text-secondary)", fontWeight: 500 }}>{label}</span>
        <span style={{ color }}>{icon}</span>
      </div>
      <div style={{ fontSize: 28, fontWeight: 700, color }}>{value}</div>
    </div>
  );
}

export default function ProfilePage() {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [loading, setLoading] = useState(true);
  const [userId, setUserId] = useState<string | null>(null);
  const [email, setEmail] = useState<string | null>(null);
  const supabase = createClient();

  useEffect(() => {
    supabase.auth.getUser().then(({ data }) => {
      if (data.user) {
        setUserId(data.user.id);
        setEmail(data.user.email || null);
      }
    });
  }, []);

  const loadProfile = useCallback(async () => {
    if (!userId) return;
    setLoading(true);
    try {
      const res = await api.resume.getProfile(userId) as any;
      setProfile(res.data || null);
    } catch {
      // no profile yet
    } finally {
      setLoading(false);
    }
  }, [userId]);

  useEffect(() => {
    if (userId) loadProfile();
  }, [userId, loadProfile]);

  const ext = profile?.extracted_json;
  const stats = {
    skills: ext?.skills?.length || 0,
    projects: ext?.projects?.length || 0,
    education: ext?.education?.length || 0,
    experience: ext?.experience?.length || 0,
  };

  return (
    <div style={{ maxWidth: 900, margin: "0 auto" }}>
      {/* Header */}
      <div style={{ marginBottom: 32 }}>
        <h1 style={{ fontSize: 26, fontWeight: 700, marginBottom: 6 }}>My Profile</h1>
        <p style={{ color: "var(--text-secondary)", fontSize: 14 }}>
          Your extracted resume data and account information
        </p>
      </div>

      {/* Account Card */}
      <div className="glass-card" style={{ padding: "24px 28px", marginBottom: 24, display: "flex", alignItems: "center", gap: 20 }}>
        <div style={{ width: 56, height: 56, borderRadius: 16, background: "var(--gradient-brand)", display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0 }}>
          <User size={24} color="white" />
        </div>
        <div style={{ flex: 1 }}>
          <p style={{ fontWeight: 600, fontSize: 16 }}>{email || "Your Account"}</p>
          <p style={{ color: "var(--text-secondary)", fontSize: 13, marginTop: 2 }}>
            {profile ? `Resume uploaded · ${new Date(profile.created_at).toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" })}` : "No resume uploaded yet"}
          </p>
        </div>
        <div style={{ display: "flex", gap: 10 }}>
          <button onClick={loadProfile}
            style={{ background: "rgba(255,255,255,0.04)", border: "1px solid var(--border)", borderRadius: 8, padding: "8px 14px", cursor: "pointer", color: "var(--text-secondary)", display: "flex", alignItems: "center", gap: 6, fontSize: 13 }}>
            <RefreshCw size={13} /> Refresh
          </button>
          <a href="/upload" className="btn-gradient"
            style={{ padding: "8px 16px", fontSize: 13, borderRadius: 8, textDecoration: "none", display: "flex", alignItems: "center", gap: 6 }}>
            <Upload size={13} /> {profile ? "Update Resume" : "Upload Resume"}
          </a>
        </div>
      </div>

      {loading ? (
        <div style={{ padding: 60, textAlign: "center" }}>
          <Loader2 size={32} className="animate-spin" style={{ margin: "0 auto 12px", display: "block" }} />
          <p style={{ color: "var(--text-secondary)", fontSize: 14 }}>Loading profile...</p>
        </div>
      ) : !profile ? (
        <div className="glass-card" style={{ padding: "60px 24px", textAlign: "center" }}>
          <div style={{ fontSize: 52, marginBottom: 16 }}>📄</div>
          <h3 style={{ fontSize: 18, fontWeight: 600, marginBottom: 8 }}>No resume uploaded yet</h3>
          <p style={{ color: "var(--text-secondary)", fontSize: 14, maxWidth: 320, margin: "0 auto 24px" }}>
            Upload your PDF resume to get started. AI will extract your skills, experience, and education automatically.
          </p>
          <a href="/upload" className="btn-gradient"
            style={{ textDecoration: "none", padding: "11px 28px", borderRadius: 10, fontSize: 14, display: "inline-flex", alignItems: "center", gap: 8 }}>
            <Upload size={15} /> Upload Resume <ChevronRight size={14} />
          </a>
        </div>
      ) : (
        <>
          {/* Stats Grid */}
          <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 16, marginBottom: 24 }}>
            <StatCard label="Skills" value={stats.skills} color="#818cf8" icon={<Code2 size={15} />} />
            <StatCard label="Projects" value={stats.projects} color="#f59e0b" icon={<Zap size={15} />} />
            <StatCard label="Education" value={stats.education} color="#22c55e" icon={<GraduationCap size={15} />} />
            <StatCard label="Experience" value={stats.experience} color="#06b6d4" icon={<Briefcase size={15} />} />
          </div>

          {/* Resume File Info */}
          <div className="glass-card" style={{ padding: "16px 22px", marginBottom: 20, display: "flex", alignItems: "center", gap: 14 }}>
            <div style={{ width: 40, height: 40, borderRadius: 10, background: "rgba(239,68,68,0.1)", border: "1px solid rgba(239,68,68,0.2)", display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0 }}>
              <FileText size={18} color="#f87171" />
            </div>
            <div style={{ flex: 1 }}>
              <p style={{ fontWeight: 600, fontSize: 14 }}>{profile.resume_filename}</p>
              <p style={{ color: "var(--text-muted)", fontSize: 12 }}>
                Parsed {new Date(profile.created_at).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })}
                · {profile.resume_text.length.toLocaleString()} characters extracted
              </p>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 6, padding: "5px 12px", background: "rgba(34,197,94,0.1)", border: "1px solid rgba(34,197,94,0.2)", borderRadius: 100 }}>
              <CheckCircle size={12} color="#22c55e" />
              <span style={{ fontSize: 12, color: "#22c55e", fontWeight: 500 }}>Parsed</span>
            </div>
          </div>

          {/* Skills */}
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20, marginBottom: 20 }}>
            <div className="glass-card" style={{ padding: "22px 24px" }}>
              <h3 style={{ fontSize: 12, fontWeight: 600, color: "var(--text-muted)", textTransform: "uppercase", letterSpacing: "0.1em", marginBottom: 14, display: "flex", alignItems: "center", gap: 6 }}>
                <Code2 size={12} color="#818cf8" /> Technical Skills
              </h3>
              <SkillGrid skills={ext?.skills || []} color="#818cf8" />
            </div>

            <div className="glass-card" style={{ padding: "22px 24px" }}>
              <h3 style={{ fontSize: 12, fontWeight: 600, color: "var(--text-muted)", textTransform: "uppercase", letterSpacing: "0.1em", marginBottom: 14, display: "flex", alignItems: "center", gap: 6 }}>
                <Zap size={12} color="#f59e0b" /> Projects
              </h3>
              <SkillGrid skills={ext?.projects || []} color="#f59e0b" />
            </div>

            <div className="glass-card" style={{ padding: "22px 24px" }}>
              <h3 style={{ fontSize: 12, fontWeight: 600, color: "var(--text-muted)", textTransform: "uppercase", letterSpacing: "0.1em", marginBottom: 14, display: "flex", alignItems: "center", gap: 6 }}>
                <GraduationCap size={12} color="#22c55e" /> Education
              </h3>
              <SkillGrid skills={ext?.education || []} color="#22c55e" />
            </div>

            <div className="glass-card" style={{ padding: "22px 24px" }}>
              <h3 style={{ fontSize: 12, fontWeight: 600, color: "var(--text-muted)", textTransform: "uppercase", letterSpacing: "0.1em", marginBottom: 14, display: "flex", alignItems: "center", gap: 6 }}>
                <Briefcase size={12} color="#06b6d4" /> Experience
              </h3>
              <SkillGrid skills={ext?.experience || []} color="#06b6d4" />
            </div>
          </div>

          {/* Next Steps */}
          <div className="glass-card" style={{ padding: "20px 24px" }}>
            <h3 style={{ fontSize: 12, fontWeight: 600, color: "var(--text-muted)", textTransform: "uppercase", letterSpacing: "0.1em", marginBottom: 14 }}>
              Next Steps
            </h3>
            <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
              <a href="/search" style={{ display: "flex", alignItems: "center", gap: 8, padding: "10px 18px", background: "rgba(99,102,241,0.1)", border: "1px solid rgba(99,102,241,0.2)", borderRadius: 10, textDecoration: "none", color: "#818cf8", fontSize: 13, fontWeight: 500 }}>
                <Zap size={14} /> Search for Jobs <ChevronRight size={13} />
              </a>
              <a href="/dashboard" style={{ display: "flex", alignItems: "center", gap: 8, padding: "10px 18px", background: "rgba(99,102,241,0.1)", border: "1px solid rgba(99,102,241,0.2)", borderRadius: 10, textDecoration: "none", color: "#818cf8", fontSize: 13, fontWeight: 500 }}>
                <Briefcase size={14} /> View Matches <ChevronRight size={13} />
              </a>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
