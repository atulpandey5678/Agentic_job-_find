"use client";
import { useState, useCallback, useEffect } from "react";
import { useRouter } from "next/navigation";
import { createClient } from "@/lib/supabase";
import { api } from "@/lib/api";
import { toast } from "sonner";
import {
  Upload, FileText, CheckCircle, Loader2,
  Sparkles, X, ChevronRight, Search, Briefcase,
} from "lucide-react";

const BACKEND = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8000";

interface ExtractedData {
  skills: string[];
  projects: string[];
  education: string[];
  experience: string[];
}

export default function UploadPage() {
  const [file, setFile] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [extracted, setExtracted] = useState<ExtractedData | null>(null);
  const [userId, setUserId] = useState<string | null>(null);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [loadingSuggestions, setLoadingSuggestions] = useState(false);
  const router = useRouter();
  const supabase = createClient();

  useEffect(() => {
    supabase.auth.getUser().then(({ data }) => {
      if (data.user) setUserId(data.user.id);
    });
  }, []);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setDragging(false);
    const dropped = e.dataTransfer.files[0];
    if (dropped && dropped.type === "application/pdf") {
      setFile(dropped);
    } else {
      toast.error("Please drop a PDF file");
    }
  }, []);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const selected = e.target.files?.[0];
    if (selected) setFile(selected);
  };

  const fetchSuggestions = async (uid: string) => {
    setLoadingSuggestions(true);
    try {
      const res = await fetch(`${BACKEND}/jobs/suggestions/${uid}`);
      const data = await res.json();
      if (data.success && data.data?.suggestions?.length) {
        setSuggestions(data.data.suggestions);
      }
    } catch {
      // silent — suggestions are optional
    } finally {
      setLoadingSuggestions(false);
    }
  };

  const handleUpload = async () => {
    if (!file || !userId) {
      toast.error("Please select a PDF file first");
      return;
    }
    setUploading(true);
    setExtracted(null);
    setSuggestions([]);
    try {
      const res = await api.resume.upload(userId, file) as any;
      if (res.data?.extracted) {
        setExtracted(res.data.extracted);
        toast.success("Resume parsed successfully!");
        // Fetch personalized suggestions in background
        fetchSuggestions(userId);
      }
    } catch (err: any) {
      toast.error(err.message || "Upload failed. Is the backend running?");
    } finally {
      setUploading(false);
    }
  };

  const goToSearch = (query?: string) => {
    const url = query ? `/search?q=${encodeURIComponent(query)}` : "/search";
    router.push(url);
  };

  const Section = ({
    title, items, color, icon,
  }: {
    title: string; items: string[]; color: string; icon: string;
  }) => (
    <div className="glass-card" style={{ padding: "20px 24px" }}>
      <h3 style={{ fontSize: 13, fontWeight: 600, color: "var(--text-secondary)", marginBottom: 14, display: "flex", alignItems: "center", gap: 6, textTransform: "uppercase", letterSpacing: "0.08em" }}>
        <span>{icon}</span> {title}
        <span style={{ marginLeft: "auto", background: color + "22", color, padding: "2px 8px", borderRadius: 100, fontSize: 11 }}>
          {items.length}
        </span>
      </h3>
      {items.length === 0 ? (
        <p style={{ fontSize: 13, color: "var(--text-muted)" }}>None extracted</p>
      ) : (
        <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
          {items.map((item, i) => (
            <span key={i} style={{ padding: "4px 12px", borderRadius: 100, fontSize: 12, fontWeight: 500, background: color + "18", color, border: `1px solid ${color}33` }}>
              {item}
            </span>
          ))}
        </div>
      )}
    </div>
  );

  return (
    <div style={{ maxWidth: 860, margin: "0 auto" }}>
      {/* Header */}
      <div style={{ marginBottom: 32 }}>
        <h1 style={{ fontSize: 26, fontWeight: 700, marginBottom: 6 }}>Upload Resume</h1>
        <p style={{ color: "var(--text-secondary)", fontSize: 14 }}>
          Upload your PDF resume — AI will extract your skills, experience, and generate personalized job suggestions
        </p>
      </div>

      {/* Upload Zone */}
      <div
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
        className="glass-card"
        style={{
          padding: "48px 32px",
          textAlign: "center",
          borderStyle: "dashed",
          borderColor: dragging ? "var(--accent-primary)" : file ? "#22c55e" : "var(--border)",
          borderWidth: 2,
          background: dragging ? "rgba(99,102,241,0.04)" : file ? "rgba(34,197,94,0.03)" : "var(--bg-card)",
          transition: "all 0.3s ease",
          cursor: "pointer",
          marginBottom: 24,
        }}
        onClick={() => document.getElementById("file-input")?.click()}
      >
        <input id="file-input" type="file" accept=".pdf" style={{ display: "none" }} onChange={handleFileChange} />

        {file ? (
          <div>
            <div style={{ width: 56, height: 56, borderRadius: 16, background: "rgba(34,197,94,0.12)", border: "1px solid rgba(34,197,94,0.3)", display: "flex", alignItems: "center", justifyContent: "center", margin: "0 auto 16px" }}>
              <FileText size={24} color="#22c55e" />
            </div>
            <p style={{ fontWeight: 600, fontSize: 15, marginBottom: 4 }}>{file.name}</p>
            <p style={{ color: "var(--text-muted)", fontSize: 13 }}>{(file.size / 1024).toFixed(0)} KB · PDF</p>
            <button
              onClick={(e) => { e.stopPropagation(); setFile(null); setExtracted(null); setSuggestions([]); }}
              style={{ marginTop: 12, background: "rgba(239,68,68,0.1)", border: "1px solid rgba(239,68,68,0.2)", color: "#ef4444", borderRadius: 8, padding: "6px 14px", fontSize: 12, cursor: "pointer", display: "inline-flex", alignItems: "center", gap: 4 }}
            >
              <X size={12} /> Remove
            </button>
          </div>
        ) : (
          <div>
            <div style={{ width: 56, height: 56, borderRadius: 16, background: "rgba(99,102,241,0.1)", border: "1px solid rgba(99,102,241,0.2)", display: "flex", alignItems: "center", justifyContent: "center", margin: "0 auto 16px" }}>
              <Upload size={24} color="#818cf8" />
            </div>
            <p style={{ fontWeight: 600, fontSize: 15, marginBottom: 6 }}>
              {dragging ? "Drop it here!" : "Drag & drop your resume"}
            </p>
            <p style={{ color: "var(--text-muted)", fontSize: 13 }}>or click to browse · PDF only · Max 10MB</p>
          </div>
        )}
      </div>

      {/* Upload Button */}
      {file && !extracted && (
        <div style={{ display: "flex", justifyContent: "center", marginBottom: 32 }}>
          <button id="upload-resume-btn" onClick={handleUpload} disabled={uploading} className="btn-gradient"
            style={{ padding: "13px 32px", fontSize: 15, display: "flex", alignItems: "center", gap: 8, opacity: uploading ? 0.75 : 1 }}>
            {uploading ? (
              <><Loader2 size={16} className="animate-spin" /> Parsing with AI...</>
            ) : (
              <><Sparkles size={16} /> Parse Resume with AI</>
            )}
          </button>
        </div>
      )}

      {/* Results */}
      {extracted && (
        <div className="animate-fade-in">
          {/* Success Banner */}
          <div style={{ background: "rgba(34,197,94,0.08)", border: "1px solid rgba(34,197,94,0.2)", borderRadius: 12, padding: "16px 20px", marginBottom: 24 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 16 }}>
              <CheckCircle size={18} color="#22c55e" />
              <div>
                <p style={{ fontWeight: 600, fontSize: 14 }}>Resume parsed successfully!</p>
                <p style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                  {extracted.skills.length} skills extracted · Choose a job search below
                </p>
              </div>
            </div>

            {/* AI-generated suggestions */}
            <div style={{ marginBottom: 12 }}>
              <p style={{ fontSize: 11, fontWeight: 600, color: "var(--text-muted)", textTransform: "uppercase", letterSpacing: "0.08em", marginBottom: 8, display: "flex", alignItems: "center", gap: 6 }}>
                <Sparkles size={11} />
                {loadingSuggestions ? "Generating suggestions from your resume..." : suggestions.length > 0 ? "Suggested searches based on your resume" : "Quick searches"}
              </p>

              {loadingSuggestions ? (
                <div style={{ display: "flex", gap: 6 }}>
                  {[1, 2, 3].map(i => (
                    <div key={i} style={{ height: 28, width: 140, borderRadius: 100, background: "rgba(255,255,255,0.05)", animation: "pulse 1.5s infinite" }} />
                  ))}
                </div>
              ) : (
                <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
                  {(suggestions.length > 0 ? suggestions : [
                    "Software Engineer Intern India",
                    "Data Analyst Fresher",
                    "Python Developer India",
                    "Internship 2025 India",
                  ]).map((s) => (
                    <button
                      key={s}
                      onClick={() => goToSearch(s)}
                      style={{
                        padding: "6px 14px", borderRadius: 100, fontSize: 12, fontWeight: 500,
                        background: "rgba(99,102,241,0.12)", border: "1px solid rgba(99,102,241,0.25)",
                        color: "#818cf8", cursor: "pointer", display: "flex", alignItems: "center", gap: 5,
                        transition: "all 0.2s",
                      }}
                    >
                      <Search size={11} /> {s}
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* Manual search button */}
            <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
              <button
                onClick={() => goToSearch()}
                className="btn-gradient"
                style={{ fontSize: 13, padding: "9px 18px", display: "flex", alignItems: "center", gap: 6 }}
              >
                <Briefcase size={13} /> Search Jobs with Custom Query <ChevronRight size={13} />
              </button>
              <span style={{ fontSize: 12, color: "var(--text-muted)" }}>or click a suggestion above</span>
            </div>
          </div>

          {/* Extracted Data Grid */}
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", gap: 16 }}>
            <Section title="Skills" items={extracted.skills} color="#818cf8" icon="⚡" />
            <Section title="Projects" items={extracted.projects} color="#f59e0b" icon="🚀" />
            <Section title="Education" items={extracted.education} color="#22c55e" icon="🎓" />
            <Section title="Experience" items={extracted.experience} color="#06b6d4" icon="💼" />
          </div>

          {/* Re-upload hint */}
          <div style={{ marginTop: 20, textAlign: "center" }}>
            <button
              onClick={() => { setFile(null); setExtracted(null); setSuggestions([]); }}
              style={{ background: "none", border: "none", color: "var(--text-muted)", fontSize: 13, cursor: "pointer", textDecoration: "underline" }}
            >
              Upload a different resume
            </button>
          </div>
        </div>
      )}

      {/* Pipeline Info */}
      {!extracted && (
        <div className="glass-card" style={{ padding: "20px 24px", marginTop: 8 }}>
          <h3 style={{ fontSize: 13, fontWeight: 600, color: "var(--text-secondary)", marginBottom: 14, textTransform: "uppercase", letterSpacing: "0.08em" }}>
            What happens when you upload?
          </h3>
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {[
              { step: "1", text: "PDF text extracted with pdfplumber + PyMuPDF fallback" },
              { step: "2", text: "GPT-4o reads your resume and extracts structured data" },
              { step: "3", text: "Skills, projects, education & experience stored securely" },
              { step: "4", text: "AI generates personalized job search suggestions for you" },
            ].map((s) => (
              <div key={s.step} style={{ display: "flex", alignItems: "flex-start", gap: 12 }}>
                <div style={{ width: 22, height: 22, borderRadius: "50%", background: "rgba(99,102,241,0.15)", border: "1px solid rgba(99,102,241,0.25)", display: "flex", alignItems: "center", justifyContent: "center", fontSize: 11, fontWeight: 700, color: "#818cf8", flexShrink: 0 }}>
                  {s.step}
                </div>
                <p style={{ fontSize: 13, color: "var(--text-secondary)", lineHeight: 1.5 }}>{s.text}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
