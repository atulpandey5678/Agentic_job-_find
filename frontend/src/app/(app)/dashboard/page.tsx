"use client";
import { useEffect, useState, useCallback, useRef } from "react";
import { createClient } from "@/lib/supabase";
import { api } from "@/lib/api";
import { toast } from "sonner";
import type { MatchResult, Profile } from "@/types";
import JobDetailModal from "@/components/JobDetailModal";
import {
  RefreshCw, Download, Mail, ExternalLink,
  Search, Filter, Loader2, TrendingUp,
  Briefcase, CheckCircle, Eye, Copy,
  Send, X, AlertCircle, CheckCircle2,
  XCircle, Clock, ChevronDown, ChevronUp,
  Square, Zap, Inbox,
} from "lucide-react";

// ─── Score Badge ──────────────────────────────────────────────────────────────
function ScoreBadge({ score }: { score: number }) {
  const cls = score >= 70 ? "score-high" : score >= 50 ? "score-medium" : "score-low";
  const label = score >= 70 ? "Great match" : score >= 50 ? "Decent match" : "Low match";
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 2 }}>
      <span className={cls} style={{ padding: "4px 12px", borderRadius: 100, fontSize: 12, fontWeight: 700, display: "inline-block", textAlign: "center" }}>
        {score.toFixed(0)}%
      </span>
      <span style={{ fontSize: 10, color: "var(--text-muted)", textAlign: "center" }}>{label}</span>
    </div>
  );
}

// ─── Contact Discovery Progress Panel ────────────────────────────────────────
interface ContactStatus {
  running: boolean;
  total: number;
  done: number;
  found: number;
  not_found: number;
  skipped: number;
  current_company: string;
  log: Array<{ company: string; status: "searching" | "found" | "not_found" | "skipped"; email: string }>;
}

// ─── Bulk Send Interfaces ─────────────────────────────────────────────────────
interface BulkSendLogEntry {
  jobId: string;
  company: string;
  status: "success" | "failed" | "skipped";
  error?: string;
  email?: string;
}

interface BulkSendStatus {
  running: boolean;
  total: number;
  processed: number;
  successes: number;
  failures: number;
  skipped: number;
  currentCompany: string;
  stopped: boolean;
  log: BulkSendLogEntry[];
}

function ContactProgressPanel({ status }: { status: ContactStatus }) {
  const [expanded, setExpanded] = useState(true);
  const pct = status.total > 0 ? Math.round((status.done / status.total) * 100) : 0;

  return (
    <div style={{
      background: "rgba(245,158,11,0.06)",
      border: "1px solid rgba(245,158,11,0.2)",
      borderRadius: 12,
      marginBottom: 16,
      overflow: "hidden",
    }}>
      {/* Header row */}
      <div
        style={{ padding: "12px 18px", display: "flex", alignItems: "center", gap: 12, cursor: "pointer" }}
        onClick={() => setExpanded(!expanded)}
      >
        {status.running
          ? <Loader2 size={15} className="animate-spin" color="#f59e0b" style={{ flexShrink: 0 }} />
          : <CheckCircle2 size={15} color="#22c55e" style={{ flexShrink: 0 }} />
        }
        <div style={{ flex: 1, minWidth: 0 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
            <span style={{ fontSize: 13, fontWeight: 600, color: status.running ? "#f59e0b" : "#22c55e" }}>
              {status.running
                ? `Searching HR emails… ${status.done}/${status.total}`
                : `HR email search complete — ${status.done}/${status.total} companies`
              }
            </span>
            <span style={{ fontSize: 11, color: "#4ade80", fontWeight: 600 }}>✓ {status.found} found</span>
            <span style={{ fontSize: 11, color: "#f87171" }}>✗ {status.not_found} not found</span>
            {status.skipped > 0 && (
              <span style={{ fontSize: 11, color: "var(--text-muted)" }}>↩ {status.skipped} cached</span>
            )}
          </div>
          {/* Progress bar */}
          <div style={{ marginTop: 7, height: 5, borderRadius: 3, background: "rgba(255,255,255,0.08)", overflow: "hidden" }}>
            <div style={{
              height: "100%", borderRadius: 3,
              background: status.running
                ? "linear-gradient(90deg, #f59e0b, #fbbf24)"
                : "linear-gradient(90deg, #22c55e, #4ade80)",
              width: `${pct}%`,
              transition: "width 0.6s ease",
            }} />
          </div>
          {status.running && status.current_company && (
            <p style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 4 }}>
              Now searching: <strong style={{ color: "#f59e0b" }}>{status.current_company}</strong>
            </p>
          )}
        </div>
        <span style={{ fontSize: 11, color: "var(--text-muted)", flexShrink: 0 }}>{pct}%</span>
        {expanded
          ? <ChevronUp size={14} color="var(--text-muted)" style={{ flexShrink: 0 }} />
          : <ChevronDown size={14} color="var(--text-muted)" style={{ flexShrink: 0 }} />
        }
      </div>

      {/* Per-company log */}
      {expanded && status.log.length > 0 && (
        <div style={{
          borderTop: "1px solid rgba(245,158,11,0.12)",
          maxHeight: 280,
          overflowY: "auto",
          padding: "8px 0",
        }}>
          {[...status.log].reverse().map((entry, i) => (
            <div key={i} style={{
              display: "flex", alignItems: "center", gap: 10,
              padding: "5px 18px",
              background: i % 2 === 0 ? "transparent" : "rgba(255,255,255,0.01)",
            }}>
              {entry.status === "found" && <CheckCircle2 size={13} color="#22c55e" style={{ flexShrink: 0 }} />}
              {entry.status === "not_found" && <XCircle size={13} color="#f87171" style={{ flexShrink: 0 }} />}
              {entry.status === "skipped" && <Clock size={13} color="#818cf8" style={{ flexShrink: 0 }} />}
              {entry.status === "searching" && <Loader2 size={13} className="animate-spin" color="#f59e0b" style={{ flexShrink: 0 }} />}

              <span style={{ fontSize: 12, fontWeight: 500, minWidth: 160, maxWidth: 200, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                {entry.company}
              </span>

              {entry.status === "found" && (
                <span style={{ fontSize: 11, color: "#4ade80", fontFamily: "monospace" }}>{entry.email}</span>
              )}
              {entry.status === "not_found" && (
                <span style={{ fontSize: 11, color: "#f87171" }}>No email found</span>
              )}
              {entry.status === "skipped" && (
                <span style={{ fontSize: 11, color: "#818cf8" }}>Already cached: {entry.email}</span>
              )}
              {entry.status === "searching" && (
                <span style={{ fontSize: 11, color: "#f59e0b" }}>Searching…</span>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// ─── Apply Modal ──────────────────────────────────────────────────────────────
function ApplyModal({
  match, userId, onClose, onSent,
}: {
  match: MatchResult; userId: string;
  onClose: () => void; onSent: (jobId: string, toEmail: string) => void;
}) {
  const [sending, setSending] = useState(false);
  const [preview, setPreview] = useState<{ subject: string; body: string; to: string } | null>(null);
  const [loadingPreview, setLoadingPreview] = useState(true);
  const [noEmail, setNoEmail] = useState(false);
  const [noSettings, setNoSettings] = useState(false);

  useEffect(() => {
    const load = async () => {
      try {
        const r = await api.emailSettings.get(userId) as any;
        if (!r.data) { setNoSettings(true); setLoadingPreview(false); return; }
        if (!match.contact_email) { setNoEmail(true); setLoadingPreview(false); return; }
        const s = r.data;
        const name = s.your_name || s.gmail_address?.split("@")[0] || "";
        const fill = (t: string) => t
          .replace(/\{\{company\}\}/g, match.company_name || "")
          .replace(/\{\{job_title\}\}/g, match.job_title || "")
          .replace(/\{\{location\}\}/g, match.location || "")
          .replace(/\{\{your_name\}\}/g, name);
        setPreview({
          to: match.contact_email,
          subject: fill(s.subject_template || "Application for {{job_title}} at {{company}}"),
          body: fill(s.body_template || ""),
        });
      } catch { setNoSettings(true); }
      finally { setLoadingPreview(false); }
    };
    load();
  }, [userId, match]);

  const handleSend = async () => {
    setSending(true);
    try {
      const res = await api.emailSettings.send(userId, match.job_id) as any;
      toast.success(`✓ Email sent to ${res.data?.to}`);
      onSent(match.job_id, res.data?.to || match.contact_email || "");
      onClose();
    } catch (err: any) {
      toast.error(err.message || "Failed to send email");
    } finally { setSending(false); }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="glass-card animate-fade-in"
        style={{ width: "100%", maxWidth: 560, padding: 0, overflow: "hidden" }}
        onClick={(e) => e.stopPropagation()}>
        <div style={{ padding: "18px 24px", borderBottom: "1px solid var(--border)", display: "flex", alignItems: "center", gap: 10 }}>
          <Send size={16} color="#818cf8" />
          <h3 style={{ fontSize: 16, fontWeight: 600 }}>Send Application Email</h3>
          <button onClick={onClose} style={{ marginLeft: "auto", background: "none", border: "none", cursor: "pointer", color: "var(--text-muted)" }}>
            <X size={18} />
          </button>
        </div>
        <div style={{ padding: "22px 24px" }}>
          {loadingPreview ? (
            <div style={{ textAlign: "center", padding: 32 }}>
              <Loader2 size={24} className="animate-spin" color="#818cf8" style={{ display: "block", margin: "0 auto 10px" }} />
              <p style={{ color: "var(--text-secondary)", fontSize: 13 }}>Loading template…</p>
            </div>
          ) : noSettings ? (
            <div style={{ textAlign: "center", padding: 24 }}>
              <AlertCircle size={32} color="#f59e0b" style={{ display: "block", margin: "0 auto 12px" }} />
              <p style={{ fontWeight: 600, marginBottom: 8 }}>Email not configured</p>
              <p style={{ color: "var(--text-secondary)", fontSize: 13, marginBottom: 20 }}>
                Go to <strong style={{ color: "white" }}>Email Settings</strong> to add your Gmail + App Password.
              </p>
              <a href="/email-settings" style={{ padding: "9px 20px", background: "var(--gradient-brand)", borderRadius: 9, color: "white", textDecoration: "none", fontSize: 13, fontWeight: 600 }}>
                Configure Email Settings →
              </a>
            </div>
          ) : noEmail ? (
            <div style={{ textAlign: "center", padding: 24 }}>
              <AlertCircle size={32} color="#ef4444" style={{ display: "block", margin: "0 auto 12px" }} />
              <p style={{ fontWeight: 600, marginBottom: 8 }}>No HR email found</p>
              <p style={{ color: "var(--text-secondary)", fontSize: 13 }}>
                No HR email found for <strong style={{ color: "white" }}>{match.company_name}</strong>.
                Click <strong style={{ color: "white" }}>Find HR Emails</strong> on the dashboard first.
              </p>
            </div>
          ) : preview ? (
            <>
              <div style={{ marginBottom: 14 }}>
                <label style={{ display: "block", fontSize: 11, fontWeight: 600, color: "var(--text-muted)", textTransform: "uppercase", letterSpacing: "0.08em", marginBottom: 5 }}>To</label>
                <div style={{ padding: "9px 14px", background: "rgba(255,255,255,0.03)", border: "1px solid var(--border)", borderRadius: 8, fontSize: 13, color: "#818cf8", display: "flex", alignItems: "center", gap: 6 }}>
                  <Mail size={13} /> {preview.to}
                </div>
              </div>
              <div style={{ marginBottom: 14 }}>
                <label style={{ display: "block", fontSize: 11, fontWeight: 600, color: "var(--text-muted)", textTransform: "uppercase", letterSpacing: "0.08em", marginBottom: 5 }}>Subject</label>
                <div style={{ padding: "9px 14px", background: "rgba(255,255,255,0.03)", border: "1px solid var(--border)", borderRadius: 8, fontSize: 13 }}>
                  {preview.subject}
                </div>
              </div>
              <div style={{ marginBottom: 20 }}>
                <label style={{ display: "block", fontSize: 11, fontWeight: 600, color: "var(--text-muted)", textTransform: "uppercase", letterSpacing: "0.08em", marginBottom: 5 }}>Body</label>
                <div style={{ padding: "12px 14px", background: "rgba(255,255,255,0.03)", border: "1px solid var(--border)", borderRadius: 8, fontSize: 12, color: "var(--text-secondary)", whiteSpace: "pre-wrap", lineHeight: 1.7, maxHeight: 200, overflowY: "auto" }}>
                  {preview.body}
                </div>
              </div>
              <p style={{ fontSize: 11, color: "var(--text-muted)", marginBottom: 16 }}>
                Attachments from Email Settings will be included automatically.
              </p>
              <div style={{ display: "flex", gap: 10 }}>
                <button onClick={handleSend} disabled={sending} className="btn-gradient"
                  style={{ flex: 1, padding: "11px 20px", fontSize: 14, display: "flex", alignItems: "center", justifyContent: "center", gap: 8 }}>
                  {sending ? <Loader2 size={15} className="animate-spin" /> : <Send size={15} />}
                  {sending ? "Sending…" : "Send Email"}
                </button>
                <button onClick={onClose}
                  style={{ padding: "11px 18px", fontSize: 13, background: "rgba(255,255,255,0.04)", border: "1px solid var(--border)", borderRadius: 10, color: "var(--text-secondary)", cursor: "pointer" }}>
                  Cancel
                </button>
              </div>
            </>
          ) : null}
        </div>
      </div>
    </div>
  );
}

// ─── Bulk Send Helpers ────────────────────────────────────────────────────────
function getEligibleJobs(matches: MatchResult[], appliedJobs: Set<string>, contactedEmails: Set<string>): MatchResult[] {
  return matches.filter(m =>
    m.contact_email != null &&
    m.contact_email.trim() !== "" &&
    !appliedJobs.has(m.job_id) &&
    !contactedEmails.has(m.contact_email.trim().toLowerCase())
  );
}

function delay(ms: number): Promise<void> {
  return new Promise(resolve => setTimeout(resolve, ms));
}

// ─── Main Dashboard ───────────────────────────────────────────────────────────
const EMPTY_CONTACT_STATUS: ContactStatus = {
  running: false, total: 0, done: 0, found: 0,
  not_found: 0, skipped: 0, current_company: "", log: [],
};

export default function DashboardPage() {
  const [matches, setMatches] = useState<MatchResult[]>([]);
  const [filtered, setFiltered] = useState<MatchResult[]>([]);
  const [loading, setLoading] = useState(true);
  const [runningMatch, setRunningMatch] = useState(false);
  const [userId, setUserId] = useState<string | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [minScore, setMinScore] = useState(0);
  const [locationFilter, setLocationFilter] = useState("");
  const [selectedMatch, setSelectedMatch] = useState<MatchResult | null>(null);
  const [applyMatch, setApplyMatch] = useState<MatchResult | null>(null);
  const [matchProgress, setMatchProgress] = useState("");
  const [appliedJobs, setAppliedJobs] = useState<Set<string>>(new Set());
  const [contactStatus, setContactStatus] = useState<ContactStatus>(EMPTY_CONTACT_STATUS);
  const [bulkStatus, setBulkStatus] = useState<BulkSendStatus | null>(null);
  const [showBulkConfirm, setShowBulkConfirm] = useState(false);
  const [similarityThreshold, setSimilarityThreshold] = useState(70);
  const [contactThreshold, setContactThreshold] = useState(70);
  const [showSmartApplyConfig, setShowSmartApplyConfig] = useState(false);
  const [emailSettingsConfigured, setEmailSettingsConfigured] = useState(false);
  const [checkingReplies, setCheckingReplies] = useState(false);
  const [repliedJobs, setRepliedJobs] = useState<Set<string>>(new Set());
  const [contactedEmails, setContactedEmails] = useState<Set<string>>(new Set());

  const matchPollRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const contactPollRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const stopRef = useRef(false);
  const supabase = createClient();

  useEffect(() => {
    supabase.auth.getUser().then(({ data }) => {
      if (data.user) setUserId(data.user.id);
    });
  }, []);

  const loadMatches = useCallback(async () => {
    if (!userId) return;
    setLoading(true);
    try {
      const res = await api.match.list(userId) as any;
      setMatches(res.data || []);
    } catch { } finally { setLoading(false); }
  }, [userId]);

  const loadProfile = useCallback(async () => {
    if (!userId) return;
    try {
      const res = await api.resume.getProfile(userId) as any;
      setProfile(res.data || null);
    } catch { }
  }, [userId]);

  const loadApplications = useCallback(async () => {
    if (!userId) return;
    try {
      const res = await api.emailSettings.applications(userId) as any;
      const apps = res.data || [];
      const ids = new Set<string>(apps.map((a: any) => a.job_id as string));
      setAppliedJobs(ids);
      // Load replied status from applications data
      const replied = new Set<string>(
        apps.filter((a: any) => a.reply_status === "replied").map((a: any) => a.job_id as string)
      );
      setRepliedJobs(replied);
    } catch { }
  }, [userId]);

  const loadContactedEmails = useCallback(async () => {
    if (!userId) return;
    try {
      const res = await api.emailSettings.contactedEmails(userId) as any;
      setContactedEmails(new Set(res.data || []));
    } catch { }
  }, [userId]);

  useEffect(() => {
    if (userId) { loadMatches(); loadProfile(); loadApplications(); loadContactedEmails(); }
  }, [userId, loadMatches, loadProfile, loadApplications, loadContactedEmails]);

  // Check if email settings are configured
  useEffect(() => {
    if (!userId) return;
    api.emailSettings.get(userId).then((res: any) => {
      setEmailSettingsConfigured(!!res?.data);
    }).catch(() => setEmailSettingsConfigured(false));
  }, [userId]);

  useEffect(() => {
    return () => {
      if (matchPollRef.current) clearInterval(matchPollRef.current);
      if (contactPollRef.current) clearInterval(contactPollRef.current);
    };
  }, []);

  useEffect(() => {
    let result = [...matches];
    if (searchQuery) result = result.filter((m) =>
      m.company_name?.toLowerCase().includes(searchQuery.toLowerCase()) ||
      m.job_title?.toLowerCase().includes(searchQuery.toLowerCase())
    );
    if (minScore > 0) result = result.filter((m) => m.score >= minScore);
    if (locationFilter) result = result.filter((m) =>
      m.location?.toLowerCase().includes(locationFilter.toLowerCase())
    );
    setFiltered(result);
  }, [matches, searchQuery, minScore, locationFilter]);

  // ── Run Match ──
  const handleRunMatch = async () => {
    if (!userId) return;
    setRunningMatch(true);
    setMatchProgress("Starting match engine…");
    try {
      await api.match.run(userId);
      toast.success("Match engine started…");
      let attempts = 0, errors = 0;
      matchPollRef.current = setInterval(async () => {
        attempts++;
        try {
          const res = await api.match.status(userId) as any;
          if (!(res?.data?.running ?? false)) {
            clearInterval(matchPollRef.current!); matchPollRef.current = null;
            setMatchProgress(""); setRunningMatch(false);
            await loadMatches();
            toast.success("Match complete! Starting HR email discovery…");
            setTimeout(() => handleRunContacts(), 1200);
          } else {
            setMatchProgress(`Matching jobs… (${attempts * 2}s)`);
          }
          errors = 0;
        } catch {
          if (++errors >= 3) {
            clearInterval(matchPollRef.current!); matchPollRef.current = null;
            setMatchProgress(""); setRunningMatch(false);
            toast.error("Connection lost while matching.");
          }
        }
        if (attempts >= 75) {
          clearInterval(matchPollRef.current!); matchPollRef.current = null;
          setMatchProgress(""); setRunningMatch(false);
          await loadMatches();
        }
      }, 2000);
    } catch (err: any) {
      toast.error(err.message || "Match failed");
      setRunningMatch(false); setMatchProgress("");
    }
  };

  // ── Run Contact Discovery ──
  const handleRunContacts = async () => {
    if (!userId) return;
    // Reset status panel
    setContactStatus({ ...EMPTY_CONTACT_STATUS, running: true });
    try {
      await api.contacts.discover(userId, 0);
      toast.success("Scanning company websites for HR emails…");
      let errors = 0;
      contactPollRef.current = setInterval(async () => {
        try {
          const res = await api.contacts.status(userId) as any;
          const d = res?.data;
          if (d) setContactStatus(d as ContactStatus);

          if (d && !d.running) {
            clearInterval(contactPollRef.current!); contactPollRef.current = null;
            await loadMatches();
            toast.success(`HR email search done — ${d.found} emails found out of ${d.total} companies`);
          }
          errors = 0;
        } catch {
          if (++errors >= 3) {
            clearInterval(contactPollRef.current!); contactPollRef.current = null;
            toast.error("Connection lost during contact discovery.");
          }
        }
      }, 1500);   // poll every 1.5s for snappy updates
    } catch (err: any) {
      toast.error(err.message || "Contact discovery failed");
      setContactStatus(EMPTY_CONTACT_STATUS);
    }
  };

  // ── Bulk Send Engine ──
  const handleBulkSend = async () => {
    if (!userId) return;
    const eligible = getEligibleJobs(matches, appliedJobs, contactedEmails);
    if (eligible.length === 0) return;

    stopRef.current = false;
    setBulkStatus({
      running: true,
      total: eligible.length,
      processed: 0,
      successes: 0,
      failures: 0,
      skipped: 0,
      currentCompany: eligible[0].company_name || "",
      stopped: false,
      log: [],
    });

    for (let i = 0; i < eligible.length; i++) {
      if (stopRef.current) break;

      const job = eligible[i];
      setBulkStatus(prev => prev ? { ...prev, currentCompany: job.company_name || "" } : prev);

      try {
        await api.emailSettings.send(userId, job.job_id);
        setAppliedJobs(prev => new Set([...prev, job.job_id]));
        setBulkStatus(prev => prev ? {
          ...prev,
          processed: prev.processed + 1,
          successes: prev.successes + 1,
          log: [...prev.log, { jobId: job.job_id, company: job.company_name || "", status: "success", email: job.contact_email || "" }],
        } : prev);
      } catch (err: any) {
        const errMsg = err.message || "Unknown error";
        const is409 = errMsg.includes("409") || errMsg.includes("already") || errMsg.includes("Already");
        setBulkStatus(prev => prev ? {
          ...prev,
          processed: prev.processed + 1,
          ...(is409 ? { skipped: prev.skipped + 1 } : { failures: prev.failures + 1 }),
          log: [...prev.log, {
            jobId: job.job_id,
            company: job.company_name || "",
            status: is409 ? "skipped" : "failed",
            error: is409 ? "Already applied" : errMsg,
          }],
        } : prev);
      }

      // Delay between sends (skip if last item or stopped)
      if (!stopRef.current && i < eligible.length - 1) {
        await delay(1000);
      }
    }

    setBulkStatus(prev => prev ? { ...prev, running: false, stopped: stopRef.current } : prev);

    // Refresh contacted emails after bulk send
    loadContactedEmails();

    // Toast summary
    setBulkStatus(prev => {
      if (prev && !prev.running) {
        if (prev.failures > 0 && prev.failures > prev.successes) {
          toast.error(`Bulk send done — ${prev.failures} failures out of ${prev.total}`);
        } else if (prev.successes > 0) {
          toast.success(`Bulk send complete — ${prev.successes} emails sent!`);
        }
      }
      return prev;
    });
  };

  // ── Smart Apply Engine (V2) ──
  const handleSmartApply = async () => {
    if (!userId) return;

    // 1. Fetch eligible opportunities for the current thresholds
    let eligible: Array<{
      job_id: string;
      company_name: string | null;
      job_title: string | null;
      similarity_score: number;
      contact_email: string | null;
      contact_type: string | null;
      contact_score: number | null;
      ats_available: boolean;
      ats_type: string | null;
      apply_method: string | null;
    }> = [];

    try {
      const res = await api.match.smartApplyEligible(userId, similarityThreshold, contactThreshold) as any;
      eligible = res?.data?.eligible || [];
    } catch (err: any) {
      toast.error(err.message || "Failed to load eligible opportunities");
      return;
    }

    if (eligible.length === 0) {
      toast("No opportunities meet the thresholds");
      return;
    }

    // 2. Run the bulk-send loop over the eligible list (reuse BulkSendStatus)
    stopRef.current = false;
    setBulkStatus({
      running: true,
      total: eligible.length,
      processed: 0,
      successes: 0,
      failures: 0,
      skipped: 0,
      currentCompany: eligible[0].company_name || "",
      stopped: false,
      log: [],
    });

    for (let i = 0; i < eligible.length; i++) {
      if (stopRef.current) break;

      const job = eligible[i];
      setBulkStatus(prev => prev ? { ...prev, currentCompany: job.company_name || "" } : prev);

      const hasEmail = !!(job.contact_email && job.contact_email.trim() !== "");

      // ATS-available opportunities without an email apply via the ATS link — skip emailing but count them
      if (!hasEmail && job.ats_available) {
        setBulkStatus(prev => prev ? {
          ...prev,
          processed: prev.processed + 1,
          skipped: prev.skipped + 1,
          log: [...prev.log, { jobId: job.job_id, company: job.company_name || "", status: "skipped", error: "Apply via ATS link" }],
        } : prev);
        if (!stopRef.current && i < eligible.length - 1) await delay(1000);
        continue;
      }

      // No email and not ATS — nothing we can do, skip
      if (!hasEmail) {
        setBulkStatus(prev => prev ? {
          ...prev,
          processed: prev.processed + 1,
          skipped: prev.skipped + 1,
          log: [...prev.log, { jobId: job.job_id, company: job.company_name || "", status: "skipped", error: "No contact email" }],
        } : prev);
        if (!stopRef.current && i < eligible.length - 1) await delay(1000);
        continue;
      }

      try {
        await api.emailSettings.send(userId, job.job_id);
        setAppliedJobs(prev => new Set([...prev, job.job_id]));
        setBulkStatus(prev => prev ? {
          ...prev,
          processed: prev.processed + 1,
          successes: prev.successes + 1,
          log: [...prev.log, { jobId: job.job_id, company: job.company_name || "", status: "success", email: job.contact_email || "" }],
        } : prev);
      } catch (err: any) {
        const errMsg = err.message || "Unknown error";
        const is409 = errMsg.includes("409") || errMsg.includes("already") || errMsg.includes("Already");
        setBulkStatus(prev => prev ? {
          ...prev,
          processed: prev.processed + 1,
          ...(is409 ? { skipped: prev.skipped + 1 } : { failures: prev.failures + 1 }),
          log: [...prev.log, {
            jobId: job.job_id,
            company: job.company_name || "",
            status: is409 ? "skipped" : "failed",
            error: is409 ? "Already applied" : errMsg,
          }],
        } : prev);
      }

      if (!stopRef.current && i < eligible.length - 1) {
        await delay(1000);
      }
    }

    setBulkStatus(prev => prev ? { ...prev, running: false, stopped: stopRef.current } : prev);

    loadContactedEmails();

    setBulkStatus(prev => {
      if (prev && !prev.running) {
        if (prev.failures > 0 && prev.failures > prev.successes) {
          toast.error(`Smart Apply done — ${prev.failures} failures out of ${prev.total}`);
        } else if (prev.successes > 0) {
          toast.success(`Smart Apply complete — ${prev.successes} emails sent!`);
        } else {
          toast(`Smart Apply done — ${prev.skipped} skipped`);
        }
      }
      return prev;
    });
  };

  const handleExport = (type: "csv" | "excel") => {
    if (!userId) return;
    window.open(type === "csv" ? api.export.csvUrl(userId) : api.export.excelUrl(userId), "_blank");
  };

  const copyEmail = (email: string, e: React.MouseEvent) => {
    e.stopPropagation();
    navigator.clipboard.writeText(email).then(() => toast.success("Email copied!"));
  };

  const handleEmailSent = (jobId: string) => {
    setAppliedJobs((prev) => new Set([...prev, jobId]));
  };

  const stats = {
    total: matches.length,
    highMatch: matches.filter((m) => m.score >= 70).length,
    withEmail: matches.filter((m) => m.contact_email).length,
    applied: appliedJobs.size,
  };

  const showContactPanel = contactStatus.running || contactStatus.done > 0;

  return (
    <div style={{ maxWidth: 1300, margin: "0 auto" }}>
      {/* Onboarding */}
      {!profile && (
        <div style={{ padding: "14px 20px", background: "rgba(99,102,241,0.08)", border: "1px solid rgba(99,102,241,0.2)", borderRadius: 12, marginBottom: 24, display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <span style={{ fontSize: 20 }}>👋</span>
            <div>
              <p style={{ fontWeight: 600, fontSize: 14 }}>Welcome! Start by uploading your resume.</p>
              <p style={{ color: "var(--text-secondary)", fontSize: 12 }}>Upload → Search Jobs → Run Match → Apply</p>
            </div>
          </div>
          <a href="/upload" className="btn-gradient" style={{ textDecoration: "none", padding: "8px 18px", fontSize: 13, borderRadius: 8, flexShrink: 0 }}>Upload Resume →</a>
        </div>
      )}

      {/* Header */}
      <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", marginBottom: 28, flexWrap: "wrap", gap: 16 }}>
        <div>
          <h1 style={{ fontSize: 26, fontWeight: 700, marginBottom: 4 }}>Job Match Dashboard</h1>
          <p style={{ color: "var(--text-secondary)", fontSize: 14 }}>AI-matched opportunities — click Apply to email HR directly</p>
        </div>
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <button onClick={handleRunMatch} disabled={runningMatch} className="btn-gradient"
            style={{ fontSize: 13, padding: "10px 18px", display: "flex", alignItems: "center", gap: 6 }}>
            {runningMatch ? <Loader2 size={14} className="animate-spin" /> : <RefreshCw size={14} />}
            {runningMatch ? (matchProgress || "Matching…") : "Run Match"}
          </button>
          <button onClick={handleRunContacts} disabled={contactStatus.running}
            style={{ fontSize: 13, padding: "10px 18px", display: "flex", alignItems: "center", gap: 6, background: "rgba(99,102,241,0.12)", border: "1px solid rgba(99,102,241,0.25)", borderRadius: 10, color: "#818cf8", cursor: contactStatus.running ? "not-allowed" : "pointer", fontWeight: 600, opacity: contactStatus.running ? 0.7 : 1 }}>
            {contactStatus.running ? <Loader2 size={14} className="animate-spin" /> : <Mail size={14} />}
            {contactStatus.running ? `Finding… ${contactStatus.done}/${contactStatus.total}` : "Find HR Emails"}
          </button>
          <div style={{ display: "flex", alignItems: "center", gap: 4 }}>
            <button
              onClick={() => setShowBulkConfirm(true)}
              disabled={bulkStatus?.running || !emailSettingsConfigured || matches.length === 0}
              title={!emailSettingsConfigured ? "Configure email settings first" : matches.length === 0 ? "No matches yet" : `Smart Apply (similarity ≥ ${similarityThreshold}%, contact ≥ ${contactThreshold})`}
              style={{ fontSize: 13, padding: "10px 18px", display: "flex", alignItems: "center", gap: 6, background: "rgba(139,92,246,0.12)", border: "1px solid rgba(139,92,246,0.25)", borderRadius: 10, color: "#a78bfa", cursor: (bulkStatus?.running || !emailSettingsConfigured || matches.length === 0) ? "not-allowed" : "pointer", fontWeight: 600, opacity: (bulkStatus?.running || !emailSettingsConfigured || matches.length === 0) ? 0.6 : 1 }}>
              {bulkStatus?.running ? (
                <>
                  <Loader2 size={14} className="animate-spin" />
                  {`Sending ${bulkStatus.processed}/${bulkStatus.total}`}
                </>
              ) : (
                <>
                  <Zap size={14} />
                  Smart Apply
                </>
              )}
            </button>
            <button
              onClick={() => setShowSmartApplyConfig(v => !v)}
              title="Configure thresholds"
              style={{ fontSize: 14, padding: "10px 11px", display: "flex", alignItems: "center", justifyContent: "center", background: showSmartApplyConfig ? "rgba(139,92,246,0.2)" : "rgba(139,92,246,0.08)", border: "1px solid rgba(139,92,246,0.25)", borderRadius: 10, color: "#a78bfa", cursor: "pointer", fontWeight: 600 }}>
              ⚙
            </button>
          </div>
          <button
            onClick={async () => {
              if (!userId) return;
              setCheckingReplies(true);
              try {
                const res = await api.emailSettings.checkReplies(userId) as any;
                const count = res?.data?.count || 0;
                const newIds = res?.data?.new_replies || [];
                if (count > 0) {
                  setRepliedJobs(prev => new Set([...prev, ...newIds]));
                  toast.success(`Found ${count} new ${count === 1 ? "reply" : "replies"}!`);
                } else {
                  toast("No new replies found");
                }
              } catch (err: any) {
                const msg = err.message || "Failed to check replies";
                if (msg.includes("wait") || msg.includes("429")) {
                  toast.error(msg);
                } else {
                  toast.error(msg);
                }
              } finally {
                setCheckingReplies(false);
              }
            }}
            disabled={checkingReplies || !emailSettingsConfigured}
            title={!emailSettingsConfigured ? "Configure email settings first" : "Check inbox for HR replies"}
            style={{ fontSize: 13, padding: "10px 18px", display: "flex", alignItems: "center", gap: 6, background: "rgba(16,185,129,0.12)", border: "1px solid rgba(16,185,129,0.25)", borderRadius: 10, color: "#10b981", cursor: (checkingReplies || !emailSettingsConfigured) ? "not-allowed" : "pointer", fontWeight: 600, opacity: (checkingReplies || !emailSettingsConfigured) ? 0.6 : 1 }}>
            {checkingReplies ? <Loader2 size={14} className="animate-spin" /> : <Inbox size={14} />}
            {checkingReplies ? "Checking…" : "Check Replies"}
          </button>
          <button onClick={() => handleExport("csv")}
            style={{ fontSize: 13, padding: "10px 18px", display: "flex", alignItems: "center", gap: 6, background: "rgba(255,255,255,0.04)", border: "1px solid var(--border)", borderRadius: 10, color: "var(--text-secondary)", cursor: "pointer" }}>
            <Download size={14} /> CSV
          </button>
          <button onClick={() => handleExport("excel")}
            style={{ fontSize: 13, padding: "10px 18px", display: "flex", alignItems: "center", gap: 6, background: "rgba(255,255,255,0.04)", border: "1px solid var(--border)", borderRadius: 10, color: "var(--text-secondary)", cursor: "pointer" }}>
            <Download size={14} /> Excel
          </button>
        </div>
      </div>

      {/* Smart Apply threshold config */}
      {showSmartApplyConfig && (
        <div className="glass-card" style={{ padding: "16px 20px", marginBottom: 18, background: "rgba(139,92,246,0.06)", border: "1px solid rgba(139,92,246,0.2)" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 14 }}>
            <Zap size={14} color="#a78bfa" />
            <span style={{ fontSize: 13, fontWeight: 600, color: "#a78bfa" }}>Smart Apply Thresholds</span>
            <span style={{ fontSize: 11, color: "var(--text-muted)" }}>
              Opportunities are eligible when they clear both thresholds, or offer a direct ATS application.
            </span>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: 24 }}>
            <div>
              <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 6 }}>
                <label style={{ fontSize: 12, color: "var(--text-secondary)", fontWeight: 500 }}>Similarity Threshold</label>
                <span style={{ fontSize: 12, fontWeight: 700, color: "#a78bfa" }}>{similarityThreshold}%</span>
              </div>
              <input type="range" min={0} max={100} value={similarityThreshold}
                onChange={(e) => setSimilarityThreshold(Number(e.target.value))}
                style={{ width: "100%", accentColor: "#8b5cf6", cursor: "pointer" }} />
            </div>
            <div>
              <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 6 }}>
                <label style={{ fontSize: 12, color: "var(--text-secondary)", fontWeight: 500 }}>Contact Quality Threshold</label>
                <span style={{ fontSize: 12, fontWeight: 700, color: "#a78bfa" }}>{contactThreshold}</span>
              </div>
              <input type="range" min={0} max={100} value={contactThreshold}
                onChange={(e) => setContactThreshold(Number(e.target.value))}
                style={{ width: "100%", accentColor: "#8b5cf6", cursor: "pointer" }} />
            </div>
          </div>
        </div>
      )}

      {/* Stats */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 16, marginBottom: 24 }}>
        {[
          { label: "Total Matches", value: stats.total, icon: Briefcase, color: "#6366f1" },
          { label: "Great Match (70%+)", value: stats.highMatch, icon: TrendingUp, color: "#22c55e" },
          { label: "With HR Email", value: stats.withEmail, icon: Mail, color: "#f59e0b" },
          { label: "Emails Sent", value: stats.applied, icon: Send, color: "#8b5cf6" },
        ].map((stat) => {
          const Icon = stat.icon;
          return (
            <div key={stat.label} className="glass-card" style={{ padding: "20px 24px" }}>
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 8 }}>
                <span style={{ fontSize: 12, color: "var(--text-secondary)", fontWeight: 500 }}>{stat.label}</span>
                <Icon size={16} color={stat.color} />
              </div>
              <div style={{ fontSize: 26, fontWeight: 700, color: stat.color }}>{stat.value}</div>
            </div>
          );
        })}
      </div>

      {/* Match running banner */}
      {runningMatch && (
        <div style={{ padding: "10px 16px", background: "rgba(99,102,241,0.08)", border: "1px solid rgba(99,102,241,0.2)", borderRadius: 10, marginBottom: 12, display: "flex", alignItems: "center", gap: 10 }}>
          <Loader2 size={14} className="animate-spin" color="#818cf8" />
          <span style={{ fontSize: 13, color: "#818cf8" }}>{matchProgress}</span>
        </div>
      )}

      {/* Live contact discovery panel */}
      {showContactPanel && <ContactProgressPanel status={contactStatus} />}

      {/* Bulk send progress panel */}
      {bulkStatus && (
        <div style={{
          background: "rgba(139,92,246,0.06)",
          border: "1px solid rgba(139,92,246,0.2)",
          borderRadius: 12,
          marginBottom: 16,
          overflow: "hidden",
        }}>
          {/* Header */}
          <div style={{ padding: "12px 18px", display: "flex", alignItems: "center", gap: 12 }}>
            {bulkStatus.running
              ? <Loader2 size={15} className="animate-spin" color="#a78bfa" style={{ flexShrink: 0 }} />
              : <CheckCircle2 size={15} color={bulkStatus.stopped ? "#f59e0b" : "#22c55e"} style={{ flexShrink: 0 }} />
            }
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
                <span style={{ fontSize: 13, fontWeight: 600, color: bulkStatus.running ? "#a78bfa" : bulkStatus.stopped ? "#f59e0b" : "#22c55e" }}>
                  {bulkStatus.running
                    ? `Sending emails… ${bulkStatus.processed}/${bulkStatus.total}`
                    : bulkStatus.stopped
                      ? `Bulk send stopped — ${bulkStatus.processed}/${bulkStatus.total} processed`
                      : `Bulk send complete — ${bulkStatus.processed}/${bulkStatus.total}`
                  }
                </span>
                <span style={{ fontSize: 11, color: "#4ade80", fontWeight: 600 }}>✓ {bulkStatus.successes} sent</span>
                <span style={{ fontSize: 11, color: "#f87171" }}>✗ {bulkStatus.failures} failed</span>
                {bulkStatus.skipped > 0 && (
                  <span style={{ fontSize: 11, color: "#fbbf24" }}>↩ {bulkStatus.skipped} skipped</span>
                )}
              </div>
              {/* Progress bar */}
              <div style={{ marginTop: 7, height: 5, borderRadius: 3, background: "rgba(255,255,255,0.08)", overflow: "hidden" }}>
                <div style={{
                  height: "100%", borderRadius: 3,
                  background: bulkStatus.running
                    ? "linear-gradient(90deg, #8b5cf6, #a78bfa)"
                    : bulkStatus.stopped
                      ? "linear-gradient(90deg, #f59e0b, #fbbf24)"
                      : "linear-gradient(90deg, #22c55e, #4ade80)",
                  width: `${bulkStatus.total > 0 ? Math.round((bulkStatus.processed / bulkStatus.total) * 100) : 0}%`,
                  transition: "width 0.6s ease",
                }} />
              </div>
              {bulkStatus.running && bulkStatus.currentCompany && (
                <p style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 4 }}>
                  Now sending: <strong style={{ color: "#a78bfa" }}>{bulkStatus.currentCompany}</strong>
                </p>
              )}
              {!bulkStatus.running && bulkStatus.stopped && (
                <p style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 4 }}>
                  Stopped by user — {bulkStatus.total - bulkStatus.processed} emails remaining
                </p>
              )}
            </div>
            <span style={{ fontSize: 11, color: "var(--text-muted)", flexShrink: 0 }}>
              {bulkStatus.total > 0 ? Math.round((bulkStatus.processed / bulkStatus.total) * 100) : 0}%
            </span>
            {bulkStatus.running && (
              <button
                onClick={() => { stopRef.current = true; }}
                style={{ fontSize: 11, padding: "5px 12px", background: "rgba(239,68,68,0.12)", border: "1px solid rgba(239,68,68,0.3)", borderRadius: 7, color: "#f87171", cursor: "pointer", fontWeight: 600, display: "flex", alignItems: "center", gap: 4, flexShrink: 0 }}>
                <Square size={10} /> Stop
              </button>
            )}
            {!bulkStatus.running && (
              <button
                onClick={() => setBulkStatus(null)}
                style={{ background: "none", border: "none", cursor: "pointer", color: "var(--text-muted)", flexShrink: 0 }}>
                <X size={14} />
              </button>
            )}
          </div>

          {/* Per-job log */}
          {bulkStatus.log.length > 0 && (
            <div style={{
              borderTop: "1px solid rgba(139,92,246,0.12)",
              maxHeight: 220,
              overflowY: "auto",
              padding: "8px 0",
            }}>
              {[...bulkStatus.log].reverse().map((entry, i) => (
                <div key={i} style={{
                  display: "flex", alignItems: "center", gap: 10,
                  padding: "5px 18px",
                  background: i % 2 === 0 ? "transparent" : "rgba(255,255,255,0.01)",
                }}>
                  {entry.status === "success" && <CheckCircle2 size={13} color="#22c55e" style={{ flexShrink: 0 }} />}
                  {entry.status === "failed" && <XCircle size={13} color="#f87171" style={{ flexShrink: 0 }} />}
                  {entry.status === "skipped" && <Clock size={13} color="#fbbf24" style={{ flexShrink: 0 }} />}

                  <span style={{ fontSize: 12, fontWeight: 500, minWidth: 160, maxWidth: 200, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                    {entry.company}
                  </span>

                  {entry.status === "success" && (
                    <span style={{ fontSize: 11, color: "#4ade80" }}>Email sent{entry.email ? ` to ${entry.email}` : ""}</span>
                  )}
                  {entry.status === "failed" && (
                    <span style={{ fontSize: 11, color: "#f87171" }}>{entry.error || "Failed"}</span>
                  )}
                  {entry.status === "skipped" && (
                    <span style={{ fontSize: 11, color: "#fbbf24" }}>{entry.error || "Already applied"}</span>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Filters */}
      <div className="glass-card" style={{ padding: "14px 18px", marginBottom: 18, display: "flex", gap: 12, flexWrap: "wrap", alignItems: "center" }}>
        <Filter size={14} color="var(--text-muted)" />
        <div style={{ position: "relative", flex: 1, minWidth: 180 }}>
          <Search size={13} style={{ position: "absolute", left: 12, top: "50%", transform: "translateY(-50%)", color: "var(--text-muted)" }} />
          <input className="input-dark" placeholder="Search company or role…" value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)} style={{ paddingLeft: 34, padding: "9px 12px 9px 34px" }} />
        </div>
        <input className="input-dark" placeholder="Location…" value={locationFilter}
          onChange={(e) => setLocationFilter(e.target.value)} style={{ width: 140, padding: "9px 12px" }} />
        <select className="input-dark" value={minScore} onChange={(e) => setMinScore(Number(e.target.value))}
          style={{ width: 150, padding: "9px 12px", cursor: "pointer" }}>
          <option value={0}>All Scores</option>
          <option value={70}>70%+ Great</option>
          <option value={50}>50%+ Decent</option>
          <option value={30}>30%+ Low</option>
        </select>
        <button onClick={loadMatches} style={{ background: "none", border: "1px solid var(--border)", borderRadius: 8, padding: "8px 12px", color: "var(--text-muted)", cursor: "pointer", display: "flex", alignItems: "center", gap: 4, fontSize: 12 }}>
          <RefreshCw size={12} /> Refresh
        </button>
        <span style={{ fontSize: 12, color: "var(--text-muted)", whiteSpace: "nowrap" }}>
          {filtered.length} result{filtered.length !== 1 ? "s" : ""}
        </span>
      </div>

      {/* Table */}
      <div className="glass-card" style={{ overflow: "hidden" }}>
        {loading ? (
          <div style={{ padding: 60, textAlign: "center" }}>
            <Loader2 size={32} className="animate-spin" style={{ margin: "0 auto 12px", display: "block", color: "var(--text-muted)" }} />
            <p style={{ fontSize: 14, color: "var(--text-secondary)" }}>Loading matches…</p>
          </div>
        ) : filtered.length === 0 ? (
          <div style={{ padding: "60px 24px", textAlign: "center" }}>
            <div style={{ fontSize: 52, marginBottom: 16 }}>🎯</div>
            <h3 style={{ fontSize: 18, fontWeight: 600, marginBottom: 8 }}>
              {matches.length > 0 ? "No results match your filters" : "No matches yet"}
            </h3>
            <p style={{ color: "var(--text-secondary)", fontSize: 13, maxWidth: 380, margin: "0 auto 20px" }}>
              {matches.length > 0 ? "Try adjusting filters." : "Search for jobs, then click Run Match."}
            </p>
            {matches.length === 0 && (
              <div style={{ display: "flex", gap: 10, justifyContent: "center", flexWrap: "wrap" }}>
                <a href="/upload" style={{ padding: "9px 18px", fontSize: 13, background: "rgba(99,102,241,0.12)", border: "1px solid rgba(99,102,241,0.25)", borderRadius: 9, color: "#818cf8", textDecoration: "none", fontWeight: 500 }}>1. Upload Resume</a>
                <a href="/search" style={{ padding: "9px 18px", fontSize: 13, background: "rgba(99,102,241,0.12)", border: "1px solid rgba(99,102,241,0.25)", borderRadius: 9, color: "#818cf8", textDecoration: "none", fontWeight: 500 }}>2. Search Jobs</a>
                <button onClick={handleRunMatch} disabled={runningMatch}
                  style={{ padding: "9px 18px", fontSize: 13, background: "rgba(34,197,94,0.12)", border: "1px solid rgba(34,197,94,0.25)", borderRadius: 9, color: "#22c55e", cursor: "pointer", fontWeight: 500 }}>3. Run Match</button>
              </div>
            )}
          </div>
        ) : (
          <div style={{ overflowX: "auto" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th style={{ minWidth: 180 }}>Company</th>
                  <th style={{ minWidth: 190 }}>Job Title</th>
                  <th style={{ minWidth: 120, textAlign: "center" }}>Score</th>
                  <th style={{ minWidth: 240 }}>HR Email / ATS</th>
                  <th style={{ minWidth: 180 }}>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((m) => {
                  const hasApplied = appliedJobs.has(m.job_id);
                  const hasReplied = repliedJobs.has(m.job_id);
                  // V2: eligibility for Smart Apply (thresholds OR direct ATS application)
                  const isReadyToApply =
                    m.ats_available === true ||
                    (m.score >= similarityThreshold &&
                      m.contact_score != null &&
                      m.contact_score >= contactThreshold);
                  // Check if this company is currently being searched
                  const isBeingSearched = contactStatus.running &&
                    contactStatus.current_company?.toLowerCase() === (m.company_name || "").toLowerCase();

                  return (
                    <tr key={m.job_id} style={{ cursor: "pointer" }} onClick={() => setSelectedMatch(m)}>
                      <td>
                        <div style={{ fontWeight: 600, fontSize: 13 }}>{m.company_name || "—"}</div>
                        <div style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 2 }}>{m.location || "Location unknown"}</div>
                      </td>
                      <td>
                        <div style={{ fontSize: 13, maxWidth: 200, lineHeight: 1.4 }}>{m.job_title || "—"}</div>
                      </td>
                      <td style={{ textAlign: "center" }}>
                        <ScoreBadge score={m.score} />
                      </td>
                      <td onClick={(e) => e.stopPropagation()}>
                        {isBeingSearched ? (
                          <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                            <Loader2 size={12} className="animate-spin" color="#f59e0b" />
                            <span style={{ fontSize: 11, color: "#f59e0b" }}>Searching…</span>
                          </div>
                        ) : (
                          <div style={{ display: "flex", flexDirection: "column", gap: 5 }}>
                            {/* ATS badge */}
                            {m.ats_available && (
                              m.ats_url ? (
                                <a href={m.ats_url} target="_blank" rel="noopener noreferrer"
                                  title="Apply directly via ATS"
                                  style={{ alignSelf: "flex-start", display: "inline-flex", alignItems: "center", gap: 4, fontSize: 10, fontWeight: 700, color: "#4ade80", background: "rgba(34,197,94,0.12)", border: "1px solid rgba(34,197,94,0.3)", borderRadius: 6, padding: "2px 8px", textDecoration: "none" }}>
                                  <Zap size={10} /> ATS: {m.ats_type || "Direct"} <ExternalLink size={9} />
                                </a>
                              ) : (
                                <span title="Direct ATS application available"
                                  style={{ alignSelf: "flex-start", display: "inline-flex", alignItems: "center", gap: 4, fontSize: 10, fontWeight: 700, color: "#4ade80", background: "rgba(34,197,94,0.12)", border: "1px solid rgba(34,197,94,0.3)", borderRadius: 6, padding: "2px 8px" }}>
                                  <Zap size={10} /> ATS: {m.ats_type || "Direct"}
                                </span>
                              )
                            )}
                            {/* Email + contact type/score */}
                            {m.contact_email ? (
                              <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                                <div>
                                  <a href={`mailto:${m.contact_email}`}
                                    style={{ fontSize: 12, color: "#818cf8", fontWeight: 600, textDecoration: "none", display: "flex", alignItems: "center", gap: 4 }}>
                                    <Mail size={11} /> {m.contact_email}
                                  </a>
                                  {(m.contact_type || m.contact_score != null) ? (
                                    <div style={{ fontSize: 10, color: "#a78bfa", marginTop: 2, fontWeight: 600 }}>
                                      {m.contact_type || "Contact"}{m.contact_score != null ? ` · ${m.contact_score}` : ""}
                                    </div>
                                  ) : m.contact_confidence ? (
                                    <div style={{ fontSize: 10, color: "var(--text-muted)", marginTop: 2 }}>{m.contact_confidence} confidence</div>
                                  ) : null}
                                </div>
                                <button onClick={(e) => copyEmail(m.contact_email!, e)} title="Copy"
                                  style={{ background: "rgba(99,102,241,0.1)", border: "1px solid rgba(99,102,241,0.2)", borderRadius: 5, padding: "3px 6px", cursor: "pointer", color: "#818cf8", flexShrink: 0 }}>
                                  <Copy size={10} />
                                </button>
                              </div>
                            ) : !m.ats_available ? (
                              <span style={{ fontSize: 11, color: "var(--text-muted)" }}>— not found yet</span>
                            ) : (
                              <span style={{ fontSize: 11, color: "var(--text-muted)" }}>Apply via ATS link</span>
                            )}
                          </div>
                        )}
                      </td>
                      <td onClick={(e) => e.stopPropagation()}>
                        <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                          <button onClick={() => setSelectedMatch(m)}
                            style={{ background: "rgba(99,102,241,0.1)", border: "1px solid rgba(99,102,241,0.2)", borderRadius: 6, padding: "5px 8px", cursor: "pointer", display: "flex", alignItems: "center", gap: 4, fontSize: 11, color: "#818cf8" }}>
                            <Eye size={11} /> JD
                          </button>
                          {!hasApplied && !hasReplied && isReadyToApply && (
                            <span title={m.ats_available ? "Direct ATS application available" : "Meets similarity & contact-quality thresholds"}
                              style={{ background: "rgba(34,197,94,0.12)", border: "1px solid rgba(34,197,94,0.3)", borderRadius: 6, padding: "5px 10px", fontSize: 11, color: "#4ade80", fontWeight: 600, display: "flex", alignItems: "center", gap: 4 }}>
                              <Zap size={11} /> Ready to Apply
                            </span>
                          )}
                          {hasReplied ? (
                            <span style={{ background: "rgba(16,185,129,0.15)", border: "1px solid rgba(16,185,129,0.35)", borderRadius: 6, padding: "5px 10px", fontSize: 11, color: "#10b981", fontWeight: 600, display: "flex", alignItems: "center", gap: 4 }}>
                              <Inbox size={11} /> Replied ✓
                            </span>
                          ) : hasApplied ? (
                            <span style={{ background: "rgba(34,197,94,0.12)", border: "1px solid rgba(34,197,94,0.25)", borderRadius: 6, padding: "5px 10px", fontSize: 11, color: "#4ade80", fontWeight: 600, display: "flex", alignItems: "center", gap: 4 }}>
                              <CheckCircle size={11} /> Applied ✓
                            </span>
                          ) : contactedEmails.has(m.contact_email?.trim().toLowerCase() || "") ? (
                            <span title="Emailed from a previous search" style={{ background: "rgba(245,158,11,0.12)", border: "1px solid rgba(245,158,11,0.25)", borderRadius: 6, padding: "5px 10px", fontSize: 11, color: "#f59e0b", fontWeight: 600, display: "flex", alignItems: "center", gap: 4 }}>
                              <AlertCircle size={11} /> Already Contacted
                            </span>
                          ) : (
                            <button onClick={() => setApplyMatch(m)}
                              style={{ background: m.contact_email ? "rgba(139,92,246,0.15)" : "rgba(255,255,255,0.04)", border: `1px solid ${m.contact_email ? "rgba(139,92,246,0.35)" : "var(--border)"}`, borderRadius: 6, padding: "5px 10px", cursor: "pointer", display: "flex", alignItems: "center", gap: 4, fontSize: 11, color: m.contact_email ? "#a78bfa" : "var(--text-muted)", fontWeight: 600 }}>
                              <Send size={11} /> Apply
                            </button>
                          )}
                          {m.job_url && (
                            <a href={m.job_url} target="_blank" rel="noopener noreferrer"
                              style={{ background: "rgba(34,197,94,0.08)", border: "1px solid rgba(34,197,94,0.2)", borderRadius: 6, padding: "5px 8px", display: "flex", alignItems: "center", gap: 4, fontSize: 11, color: "#4ade80", textDecoration: "none" }}>
                              <ExternalLink size={11} />
                            </a>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Profile bar */}
      {profile && (
        <div className="glass-card" style={{ padding: "16px 20px", marginTop: 20, display: "flex", alignItems: "center", gap: 12 }}>
          <div style={{ width: 36, height: 36, borderRadius: 10, background: "rgba(34,197,94,0.12)", border: "1px solid rgba(34,197,94,0.2)", display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0 }}>
            <CheckCircle size={16} color="#22c55e" />
          </div>
          <div style={{ flex: 1 }}>
            <p style={{ fontSize: 13, fontWeight: 500 }}>Resume: {profile.resume_filename}</p>
            <p style={{ fontSize: 12, color: "var(--text-secondary)" }}>
              {profile.extracted_json?.skills?.length || 0} skills · {profile.extracted_json?.experience?.length || 0} experience entries
            </p>
          </div>
          <a href="/upload" style={{ fontSize: 12, color: "#818cf8", textDecoration: "none" }}>Update →</a>
        </div>
      )}

      {selectedMatch && <JobDetailModal match={selectedMatch} onClose={() => setSelectedMatch(null)} />}
      {applyMatch && userId && (
        <ApplyModal match={applyMatch} userId={userId} onClose={() => setApplyMatch(null)} onSent={handleEmailSent} />
      )}

      {/* Bulk Confirm Modal */}
      {showBulkConfirm && (
        <div className="modal-backdrop" onClick={() => setShowBulkConfirm(false)}>
          <div className="glass-card animate-fade-in"
            style={{ width: "100%", maxWidth: 440, padding: 0, overflow: "hidden" }}
            onClick={(e) => e.stopPropagation()}>
            <div style={{ padding: "18px 24px", borderBottom: "1px solid var(--border)", display: "flex", alignItems: "center", gap: 10 }}>
              <Zap size={16} color="#a78bfa" />
              <h3 style={{ fontSize: 16, fontWeight: 600 }}>Smart Apply — Confirm</h3>
              <button onClick={() => setShowBulkConfirm(false)} style={{ marginLeft: "auto", background: "none", border: "none", cursor: "pointer", color: "var(--text-muted)" }}>
                <X size={18} />
              </button>
            </div>
            <div style={{ padding: "24px" }}>
              <p style={{ fontSize: 14, marginBottom: 8, fontWeight: 500 }}>
                Apply to all eligible opportunities?
              </p>
              <p style={{ fontSize: 12, color: "var(--text-secondary)", marginBottom: 24, lineHeight: 1.6 }}>
                Opportunities qualify when their similarity score is at least <strong style={{ color: "#a78bfa" }}>{similarityThreshold}%</strong> and
                contact quality is at least <strong style={{ color: "#a78bfa" }}>{contactThreshold}</strong>, or when a direct ATS application is available.
                Emails are sent sequentially with a 1-second delay; ATS-only opportunities are skipped (apply via their link). You can stop at any time.
              </p>
              <div style={{ display: "flex", gap: 10 }}>
                <button
                  onClick={() => { setShowBulkConfirm(false); handleSmartApply(); }}
                  className="btn-gradient"
                  style={{ flex: 1, padding: "11px 20px", fontSize: 14, display: "flex", alignItems: "center", justifyContent: "center", gap: 8 }}>
                  <Zap size={15} /> Confirm & Apply
                </button>
                <button
                  onClick={() => setShowBulkConfirm(false)}
                  style={{ padding: "11px 18px", fontSize: 13, background: "rgba(255,255,255,0.04)", border: "1px solid var(--border)", borderRadius: 10, color: "var(--text-secondary)", cursor: "pointer" }}>
                  Cancel
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
