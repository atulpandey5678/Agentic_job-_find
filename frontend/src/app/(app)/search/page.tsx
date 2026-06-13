"use client";
import { useState, useEffect, useRef } from "react";
import { useSearchParams } from "next/navigation";
import { createClient } from "@/lib/supabase";
import { api } from "@/lib/api";
import { toast } from "sonner";
import {
  Search, Loader2, ChevronRight,
  Clock, Briefcase, Terminal, CheckCircle2,
  AlertCircle, Zap, Sparkles,
} from "lucide-react";

const BACKEND = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8000";

const FALLBACK_QUERIES = [
  "Data Analyst Internship Mumbai",
  "Machine Learning Engineer India Remote",
  "Frontend Developer Internship Bangalore",
  "AI Internship Remote",
  "Python Developer Fresher India",
  "Data Science Internship Pune",
];

interface SearchHistoryEntry {
  query: string;
  timestamp: number;
  jobCount?: number;
}

function getRecent(): SearchHistoryEntry[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = JSON.parse(localStorage.getItem("career_ai_recent") || "[]");
    // Migrate old string-based entries to objects
    return raw.map((r: any) => typeof r === "string" ? { query: r, timestamp: Date.now() } : r);
  }
  catch { return []; }
}
function saveRecent(q: string, jobCount?: number) {
  const ex = getRecent().filter((r) => r.query !== q);
  const entry: SearchHistoryEntry = { query: q, timestamp: Date.now(), jobCount };
  localStorage.setItem("career_ai_recent", JSON.stringify([entry, ...ex].slice(0, 10)));
}

// Log line icons
function LogIcon({ msg }: { msg: string }) {
  if (msg.includes("Done!") || msg.includes("complete") || msg.includes("saved"))
    return <CheckCircle2 size={12} color="#22c55e" style={{ flexShrink: 0 }} />;
  if (msg.includes("error") || msg.includes("failed") || msg.includes("Error"))
    return <AlertCircle size={12} color="#ef4444" style={{ flexShrink: 0 }} />;
  if (msg.includes("Scraping") || msg.includes("Checking") || msg.includes("Searching"))
    return <Zap size={12} color="#f59e0b" style={{ flexShrink: 0 }} />;
  return <span style={{ width: 12, height: 12, borderRadius: "50%", background: "#818cf8", flexShrink: 0, display: "inline-block" }} />;
}

function LogColor(msg: string): string {
  if (msg.includes("Done!") || msg.includes("saved") || msg.includes("complete")) return "#4ade80";
  if (msg.includes("error") || msg.includes("failed") || msg.includes("Error")) return "#f87171";
  if (msg.includes("Scraping") || msg.includes("Checking") || msg.includes("Searching")) return "#fbbf24";
  if (msg.includes("Found") || msg.includes("returned")) return "#818cf8";
  return "#9090aa";
}

export default function SearchPage() {
  const searchParams = useSearchParams();
  const [query, setQuery] = useState(searchParams.get("q") || "");
  const [searching, setSearching] = useState(false);
  const [done, setDone] = useState(false);
  const [jobCount, setJobCount] = useState(0);
  const [userId, setUserId] = useState<string | null>(null);
  const [recent, setRecent] = useState<SearchHistoryEntry[]>([]);
  const [logs, setLogs] = useState<string[]>([]);
  const [suggestions, setSuggestions] = useState<string[]>(FALLBACK_QUERIES);
  const [suggestionsPersonalized, setSuggestionsPersonalized] = useState(false);
  const logRef = useRef<HTMLDivElement>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const lastQueryRef = useRef<string>("");
  const supabase = createClient();

  useEffect(() => {
    supabase.auth.getUser().then(({ data }) => {
      if (data.user) {
        setUserId(data.user.id);
        // Load personalized suggestions from backend
        fetch(`${BACKEND}/jobs/suggestions/${data.user.id}`)
          .then(r => r.json())
          .then(d => {
            if (d.success && d.data?.suggestions?.length) {
              setSuggestions(d.data.suggestions);
              setSuggestionsPersonalized(d.data.personalized || false);
            }
          })
          .catch(() => {}); // silent fallback
      }
    });
    setRecent(getRecent());
  }, []);

  // Auto-scroll log to bottom
  useEffect(() => {
    if (logRef.current) {
      logRef.current.scrollTop = logRef.current.scrollHeight;
    }
  }, [logs]);

  // Cleanup on unmount
  useEffect(() => {
    return () => { if (pollRef.current) clearInterval(pollRef.current); };
  }, []);

  const appendLog = (msg: string) => {
    setLogs((prev) => [...prev, msg]);
  };

  const pollStatus = (uid: string) => {
    let attempts = 0;
    pollRef.current = setInterval(async () => {
      attempts++;
      try {
        const res = await fetch(`${BACKEND}/jobs/status/${uid}`);
        const data = await res.json();
        const { running, logs: newLogs, latest } = data.data || {};

        // Show new logs
        if (newLogs && newLogs.length > 0) {
          setLogs(newLogs); // replace with server logs (they track count)
        }

        // Get job count
        const jobRes = await fetch(`${BACKEND}/jobs/${uid}`);
        const jobData = await jobRes.json();
        const count = jobData.data?.length || 0;
        if (count > 0) setJobCount(count);

        // Stop when done
        if (!running) {
          clearInterval(pollRef.current!);
          setSearching(false);
          setDone(true);
          if (count === 0) {
            appendLog("No Google Jobs found. If this keeps happening, add SERPAPI_KEY to backend/.env for reliable access.");
            toast.warning("No Google Jobs found. Try a different query or check SERPAPI_KEY.");
          } else {
            toast.success(`Found ${count} Google Jobs! Running match engine automatically…`);
            // Update search history with job count
            if (lastQueryRef.current) {
              saveRecent(lastQueryRef.current, count);
              setRecent(getRecent());
            }
            // Auto-trigger match engine
            try {
              await fetch(`${BACKEND}/match/run`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ user_id: uid }),
              });
              appendLog("✓ Match engine started automatically — go to Dashboard to see results.");
            } catch {
              appendLog("Could not auto-start match engine — click Run Match on Dashboard.");
            }
            return;
          }
        } else if (attempts >= 60) {
          // 3-min timeout
          clearInterval(pollRef.current!);
          setSearching(false);
          setDone(true);
          toast.error("Search timed out. Check backend logs.");
        }
      } catch (e) {
        if (attempts >= 5) {
          clearInterval(pollRef.current!);
          setSearching(false);
        }
      }
    }, 2000);
  };

  const handleSearch = async (q?: string) => {
    const sq = (q || query).trim();
    if (!sq) { toast.error("Enter a search query first"); return; }
    if (!userId) { toast.error("Not logged in — please refresh"); return; }

    setSearching(true);
    setDone(false);
    setJobCount(0);
    setLogs([]);
    if (pollRef.current) clearInterval(pollRef.current);

    saveRecent(sq);
    lastQueryRef.current = sq;
    setRecent(getRecent());

    try {
      await api.jobs.search(userId, sq);
      appendLog(`Search started: "${sq}"`);
      toast.success("Search started! Watching progress below...");
      pollStatus(userId);
    } catch (err: any) {
      toast.error(err.message || "Search failed — is the backend running?");
      setSearching(false);
    }
  };

  return (
    <div style={{ maxWidth: 800, margin: "0 auto" }}>
      {/* Header */}
      <div style={{ marginBottom: 28 }}>
        <h1 style={{ fontSize: 26, fontWeight: 700, marginBottom: 6 }}>Search Jobs</h1>
        <p style={{ color: "var(--text-secondary)", fontSize: 14 }}>
          AI searches Google Jobs only.
        </p>
      </div>

      {/* Search Box */}
      <div className="glass-card" style={{ padding: "22px 26px", marginBottom: 20 }}>
        <label style={{ display: "block", fontSize: 11, fontWeight: 600, marginBottom: 10, color: "var(--text-muted)", textTransform: "uppercase", letterSpacing: "0.1em" }}>
          Search Intent
        </label>
        <div style={{ display: "flex", gap: 10 }}>
          <div style={{ position: "relative", flex: 1 }}>
            <Search size={15} style={{ position: "absolute", left: 13, top: "50%", transform: "translateY(-50%)", color: "var(--text-muted)" }} />
            <input
              id="job-search-input"
              className="input-dark"
              placeholder="e.g. Data Analyst Internship Mumbai"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && !searching && handleSearch()}
              style={{ paddingLeft: 40, fontSize: 14 }}
              disabled={searching}
            />
          </div>
          <button
            id="job-search-btn"
            onClick={() => handleSearch()}
            disabled={searching || !query.trim()}
            className="btn-gradient"
            style={{ padding: "11px 22px", fontSize: 14, display: "flex", alignItems: "center", gap: 7, flexShrink: 0, opacity: (searching || !query.trim()) ? 0.6 : 1 }}
          >
            {searching ? <Loader2 size={14} className="animate-spin" /> : <Search size={14} />}
            {searching ? "Searching..." : "Search"}
          </button>
        </div>

        {/* Suggestion chips — personalized or fallback */}
        <div style={{ marginTop: 14 }}>
          <p style={{ fontSize: 10, fontWeight: 600, color: "var(--text-muted)", textTransform: "uppercase", letterSpacing: "0.08em", marginBottom: 8, display: "flex", alignItems: "center", gap: 5 }}>
            {suggestionsPersonalized
              ? <><Sparkles size={10} /> Based on your resume</>
              : <><Briefcase size={10} /> Example searches</>}
          </p>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
            {suggestions.map((q) => (
              <button key={q} onClick={() => { setQuery(q); }} disabled={searching}
                style={{ padding: "5px 12px", borderRadius: 100, fontSize: 11, fontWeight: 500, background: suggestionsPersonalized ? "rgba(34,197,94,0.08)" : "rgba(99,102,241,0.08)", border: `1px solid ${suggestionsPersonalized ? "rgba(34,197,94,0.2)" : "rgba(99,102,241,0.15)"}`, color: suggestionsPersonalized ? "#4ade80" : "#818cf8", cursor: "pointer" }}>
                {q}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Live Log Terminal */}
      {(searching || (done && logs.length > 0)) && (
        <div className="glass-card" style={{ marginBottom: 20, overflow: "hidden" }}>
          {/* Terminal Header */}
          <div style={{ display: "flex", alignItems: "center", gap: 10, padding: "12px 18px", borderBottom: "1px solid var(--border)", background: "rgba(99,102,241,0.05)" }}>
            <Terminal size={14} color="#818cf8" />
            <span style={{ fontSize: 12, fontWeight: 600, color: "#818cf8" }}>Backend Live Log</span>
            {searching && <Loader2 size={12} className="animate-spin" color="#818cf8" style={{ marginLeft: "auto" }} />}
            {done && <CheckCircle2 size={13} color="#22c55e" style={{ marginLeft: "auto" }} />}
            {jobCount > 0 && (
              <span style={{ background: "rgba(34,197,94,0.12)", color: "#22c55e", padding: "2px 10px", borderRadius: 100, fontSize: 11, fontWeight: 600 }}>
                {jobCount} jobs found
              </span>
            )}
          </div>

          {/* Log Lines */}
          <div
            ref={logRef}
            style={{
              padding: "14px 18px",
              fontFamily: "'Courier New', Courier, monospace",
              fontSize: 12,
              lineHeight: 1.7,
              maxHeight: 260,
              overflowY: "auto",
              background: "rgba(0,0,0,0.2)",
            }}
          >
            {logs.length === 0 ? (
              <p style={{ color: "var(--text-muted)", fontSize: 12 }}>Waiting for backend...</p>
            ) : (
              logs.map((line, i) => (
                <div key={i} style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 2 }}>
                  <LogIcon msg={line} />
                  <span style={{ color: LogColor(line) }}>{line}</span>
                </div>
              ))
            )}
            {searching && (
              <div style={{ display: "flex", alignItems: "center", gap: 8, marginTop: 4 }}>
                <Loader2 size={11} className="animate-spin" color="#818cf8" />
                <span style={{ color: "var(--text-muted)", fontSize: 11 }}>running...</span>
              </div>
            )}
          </div>

          {/* Progress bar */}
          {searching && (
            <div style={{ padding: "0 18px 14px" }}>
              <div className="progress-bar" style={{ marginTop: 8 }}>
                <div
                  className="progress-fill"
                  style={{ width: `${Math.min(95, (jobCount / 20) * 100 + (logs.length * 3))}%`, transition: "width 1s ease" }}
                />
              </div>
            </div>
          )}
        </div>
      )}

      {/* Done Banner */}
      {done && jobCount > 0 && (
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "14px 20px", background: "rgba(34,197,94,0.07)", border: "1px solid rgba(34,197,94,0.2)", borderRadius: 12, marginBottom: 20 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <CheckCircle2 size={18} color="#22c55e" />
            <div>
              <p style={{ fontWeight: 600, fontSize: 14 }}>Found {jobCount} jobs!</p>
              <p style={{ color: "var(--text-secondary)", fontSize: 12 }}>Match engine is running in the background. Open Dashboard to see results.</p>
            </div>
          </div>
          <a href="/dashboard" style={{ display: "flex", alignItems: "center", gap: 6, padding: "9px 18px", background: "var(--gradient-brand)", borderRadius: 9, color: "white", textDecoration: "none", fontSize: 13, fontWeight: 600, flexShrink: 0 }}>
            Dashboard <ChevronRight size={14} />
          </a>
        </div>
      )}

      {/* Recent Searches */}
      {recent.length > 0 && !searching && (
        <div className="glass-card" style={{ padding: "18px 22px", marginBottom: 16 }}>
          <h3 style={{ fontSize: 11, fontWeight: 600, color: "var(--text-muted)", marginBottom: 12, textTransform: "uppercase", letterSpacing: "0.1em", display: "flex", alignItems: "center", gap: 6 }}>
            <Clock size={12} /> Recent Searches
          </h3>
          {recent.map((entry) => (
            <button key={entry.query + entry.timestamp} onClick={() => { setQuery(entry.query); }}
              style={{ display: "flex", width: "100%", alignItems: "center", gap: 10, background: "none", border: "none", cursor: "pointer", padding: "7px 4px", textAlign: "left" }}>
              <Clock size={12} color="var(--text-muted)" />
              <span style={{ fontSize: 13, color: "var(--text-secondary)", flex: 1 }}>{entry.query}</span>
              {entry.jobCount != null && entry.jobCount > 0 && (
                <span style={{ fontSize: 10, color: "#4ade80", background: "rgba(34,197,94,0.1)", padding: "2px 7px", borderRadius: 100, fontWeight: 600 }}>
                  {entry.jobCount} jobs
                </span>
              )}
              <span style={{ fontSize: 10, color: "var(--text-muted)", minWidth: 50, textAlign: "right" }}>
                {new Date(entry.timestamp).toLocaleDateString(undefined, { month: "short", day: "numeric" })}
              </span>
              <ChevronRight size={12} color="var(--text-muted)" />
            </button>
          ))}
        </div>
      )}

      {/* How It Works */}
      <div className="glass-card" style={{ padding: "18px 22px" }}>
        <h3 style={{ fontSize: 11, fontWeight: 600, color: "var(--text-muted)", marginBottom: 12, textTransform: "uppercase", letterSpacing: "0.1em", display: "flex", alignItems: "center", gap: 6 }}>
          <Briefcase size={12} /> How It Works
        </h3>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))", gap: 10 }}>
          {[
            { icon: "🧠", title: "AI Query Gen", desc: "GPT creates 5 targeted search variants" },
            { icon: "🔍", title: "Google Jobs Only", desc: "Searches Google Jobs results for matching roles" },
            { icon: "📋", title: "Requirements", desc: "GPT extracts required skills per job" },
            { icon: "💾", title: "Saved Securely", desc: "Only visible to you in your dashboard" },
          ].map((item) => (
            <div key={item.title} style={{ padding: 12, background: "rgba(255,255,255,0.02)", borderRadius: 9, border: "1px solid var(--border)" }}>
              <div style={{ fontSize: 20, marginBottom: 6 }}>{item.icon}</div>
              <div style={{ fontSize: 11, fontWeight: 600, marginBottom: 3 }}>{item.title}</div>
              <div style={{ fontSize: 11, color: "var(--text-muted)", lineHeight: 1.5 }}>{item.desc}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
