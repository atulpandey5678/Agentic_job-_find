"use client";
import { X, ExternalLink, MapPin, Building2, CheckCircle, XCircle, Mail, Star } from "lucide-react";
import type { MatchResult } from "@/types";

interface Props {
  match: MatchResult;
  onClose: () => void;
}

export default function JobDetailModal({ match, onClose }: Props) {
  const score = match.score ?? 0;
  const scoreColor = score >= 80 ? "#22c55e" : score >= 60 ? "#f59e0b" : "#ef4444";

  return (
    <div
      style={{
        position: "fixed", inset: 0, zIndex: 1000,
        background: "rgba(0,0,0,0.7)", backdropFilter: "blur(6px)",
        display: "flex", alignItems: "center", justifyContent: "center",
        padding: 24,
      }}
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <div
        className="glass-card animate-fade-in"
        style={{ width: "100%", maxWidth: 620, maxHeight: "90vh", overflowY: "auto", padding: "32px 36px", position: "relative" }}
      >
        {/* Close button */}
        <button
          onClick={onClose}
          style={{ position: "absolute", top: 16, right: 16, background: "rgba(255,255,255,0.06)", border: "1px solid var(--border)", borderRadius: 8, width: 32, height: 32, display: "flex", alignItems: "center", justifyContent: "center", cursor: "pointer", color: "var(--text-secondary)" }}
        >
          <X size={16} />
        </button>

        {/* Header */}
        <div style={{ marginBottom: 24 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 6 }}>
            <div style={{ width: 40, height: 40, borderRadius: 10, background: "rgba(99,102,241,0.12)", border: "1px solid rgba(99,102,241,0.2)", display: "flex", alignItems: "center", justifyContent: "center" }}>
              <Building2 size={18} color="#818cf8" />
            </div>
            <div>
              <h2 style={{ fontSize: 18, fontWeight: 700 }}>{match.job_title || "Unknown Role"}</h2>
              <p style={{ fontSize: 13, color: "var(--text-secondary)" }}>{match.company_name || "Unknown Company"}</p>
            </div>
          </div>

          <div style={{ display: "flex", gap: 12, flexWrap: "wrap", marginTop: 12 }}>
            {match.location && (
              <span style={{ display: "flex", alignItems: "center", gap: 5, fontSize: 12, color: "var(--text-secondary)" }}>
                <MapPin size={12} /> {match.location}
              </span>
            )}
            {match.source && (
              <span style={{ display: "flex", alignItems: "center", gap: 5, fontSize: 12, color: "var(--text-secondary)" }}>
                <Star size={12} /> {match.source}
              </span>
            )}
          </div>
        </div>

        {/* Resume/JD Score */}
        <div className="glass-card" style={{ padding: "16px 20px", marginBottom: 20, background: `${scoreColor}08`, borderColor: `${scoreColor}22` }}>
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 10 }}>
            <span style={{ fontSize: 13, fontWeight: 600, color: "var(--text-secondary)" }}>Resume/JD Score</span>
            <span style={{ fontSize: 22, fontWeight: 800, color: scoreColor }}>{score.toFixed(0)}%</span>
          </div>
          <div className="progress-bar">
            <div className="progress-fill" style={{ width: `${score}%`, background: scoreColor }} />
          </div>
        </div>

        {/* Matched Skills */}
        {match.matched_skills?.length > 0 && (
          <div style={{ marginBottom: 20 }}>
            <h3 style={{ fontSize: 12, fontWeight: 600, color: "var(--text-muted)", textTransform: "uppercase", letterSpacing: "0.08em", marginBottom: 10, display: "flex", alignItems: "center", gap: 6 }}>
              <CheckCircle size={12} color="#22c55e" /> Matched Skills ({match.matched_skills.length})
            </h3>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
              {match.matched_skills.map((s) => (
                <span key={s} className="skill-chip skill-matched">{s}</span>
              ))}
            </div>
          </div>
        )}

        {/* Missing Skills */}
        {match.missing_skills?.length > 0 && (
          <div style={{ marginBottom: 20 }}>
            <h3 style={{ fontSize: 12, fontWeight: 600, color: "var(--text-muted)", textTransform: "uppercase", letterSpacing: "0.08em", marginBottom: 10, display: "flex", alignItems: "center", gap: 6 }}>
              <XCircle size={12} color="#ef4444" /> Skills to Develop ({match.missing_skills.length})
            </h3>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
              {match.missing_skills.map((s) => (
                <span key={s} className="skill-chip skill-missing">{s}</span>
              ))}
            </div>
          </div>
        )}

        {/* Contact */}
        {match.contact_email && (
          <div style={{ padding: "14px 18px", background: "rgba(99,102,241,0.06)", border: "1px solid rgba(99,102,241,0.15)", borderRadius: 10, marginBottom: 20 }}>
            <h3 style={{ fontSize: 12, fontWeight: 600, color: "var(--text-muted)", textTransform: "uppercase", letterSpacing: "0.08em", marginBottom: 8, display: "flex", alignItems: "center", gap: 6 }}>
              <Mail size={12} color="#818cf8" /> Company HR Email
            </h3>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
              <span style={{ fontSize: 14, color: "#818cf8", fontWeight: 500 }}>{match.contact_email}</span>
              <span style={{ fontSize: 11, background: "rgba(34,197,94,0.12)", color: "#22c55e", border: "1px solid rgba(34,197,94,0.2)", borderRadius: 100, padding: "2px 8px" }}>
                {match.contact_confidence || "High"}
              </span>
            </div>
            <p style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 6 }}>Source: {match.contact_source}</p>
          </div>
        )}

        {/* Actions */}
        <div style={{ display: "flex", gap: 10 }}>
          {match.job_url && (
            <a
              href={match.job_url}
              target="_blank"
              rel="noopener noreferrer"
              className="btn-gradient"
              style={{ flex: 1, padding: "11px", fontSize: 13, borderRadius: 10, textDecoration: "none", display: "flex", alignItems: "center", justifyContent: "center", gap: 6 }}
            >
              View Job Listing <ExternalLink size={13} />
            </a>
          )}
          <button
            onClick={onClose}
            style={{ flex: 1, padding: "11px", fontSize: 13, borderRadius: 10, background: "rgba(255,255,255,0.04)", border: "1px solid var(--border)", color: "var(--text-secondary)", cursor: "pointer", fontWeight: 500 }}
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
