"use client";
import { useState, useEffect } from "react";
import { createClient } from "@/lib/supabase";
import { api } from "@/lib/api";
import { toast } from "sonner";
import {
  Upload, Send, Loader2, CheckCircle2, XCircle,
  AlertCircle, FileText, Trash2, Plus, Clock,
} from "lucide-react";

interface Recipient {
  company: string;
  email: string;
  job_title: string;
  selected: boolean;
}

interface SendResult {
  company: string;
  email: string;
  status: "sent" | "skipped" | "failed";
  reason?: string;
}

export default function QuickSendPage() {
  const [userId, setUserId] = useState<string | null>(null);
  const [rawText, setRawText] = useState("");
  const [recipients, setRecipients] = useState<Recipient[]>([]);
  const [sending, setSending] = useState(false);
  const [results, setResults] = useState<SendResult[] | null>(null);
  const [progress, setProgress] = useState("");
  const supabase = createClient();

  useEffect(() => {
    supabase.auth.getUser().then(({ data }) => {
      if (data.user) setUserId(data.user.id);
    });
  }, []);

  const parseInput = () => {
    const lines = rawText.trim().split("\n").filter(l => l.trim());
    const parsed: Recipient[] = [];

    for (const line of lines) {
      // Try comma-separated first, then tab-separated
      let parts = line.includes("\t") ? line.split("\t") : line.split(",");
      parts = parts.map(p => p.trim()).filter(p => p);

      if (parts.length >= 2) {
        const company = parts[0].replace(/^["']|["']$/g, "");
        const email = parts[1].replace(/^["']|["']$/g, "");
        const job_title = parts[2]?.replace(/^["']|["']$/g, "") || "";

        // Basic email validation
        if (email.includes("@") && email.includes(".")) {
          parsed.push({ company, email, job_title, selected: true });
        }
      }
    }

    if (parsed.length === 0) {
      toast.error("No valid entries found. Format: Company, Email, Job Title (one per line)");
      return;
    }

    setRecipients(parsed);
    setResults(null);
    toast.success(`Parsed ${parsed.length} recipients`);
  };

  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = (ev) => {
      const text = ev.target?.result as string;
      setRawText(text);
      toast.success(`Loaded ${file.name}`);
    };
    reader.readAsText(file);
  };

  const toggleRecipient = (idx: number) => {
    setRecipients(prev => prev.map((r, i) => i === idx ? { ...r, selected: !r.selected } : r));
  };

  const removeRecipient = (idx: number) => {
    setRecipients(prev => prev.filter((_, i) => i !== idx));
  };

  const handleSendAll = async () => {
    if (!userId) { toast.error("Not logged in"); return; }
    const selected = recipients.filter(r => r.selected);
    if (selected.length === 0) { toast.error("No recipients selected"); return; }

    setSending(true);
    setResults(null);
    setProgress(`Sending to ${selected.length} recipients...`);

    try {
      const res = await api.emailSettings.sendBulk(userId, selected.map(r => ({
        company: r.company,
        email: r.email,
        job_title: r.job_title,
      }))) as any;

      setResults(res.data?.results || []);
      const sent = res.data?.sent || 0;
      const skipped = res.data?.skipped || 0;
      const failed = res.data?.failed || 0;
      toast.success(`Done! ${sent} sent, ${skipped} skipped, ${failed} failed`);
    } catch (err: any) {
      toast.error(err.message || "Bulk send failed");
    } finally {
      setSending(false);
      setProgress("");
    }
  };

  const selectedCount = recipients.filter(r => r.selected).length;

  return (
    <div style={{ maxWidth: 900, margin: "0 auto" }}>
      {/* Header */}
      <div style={{ marginBottom: 28 }}>
        <h1 style={{ fontSize: 26, fontWeight: 700, marginBottom: 6 }}>Quick Send</h1>
        <p style={{ color: "var(--text-secondary)", fontSize: 14 }}>
          Paste or upload a list of companies + HR emails. Your configured template will be sent to each one.
        </p>
      </div>

      {/* Input Section */}
      {recipients.length === 0 && (
        <div className="glass-card" style={{ padding: "24px 28px", marginBottom: 20 }}>
          <label style={{ display: "block", fontSize: 11, fontWeight: 600, marginBottom: 10, color: "var(--text-muted)", textTransform: "uppercase", letterSpacing: "0.1em" }}>
            Paste CSV Data (Company, Email, Job Title)
          </label>
          <textarea
            value={rawText}
            onChange={(e) => setRawText(e.target.value)}
            placeholder={"Acme Corp, hr@acme.com, Software Engineer Intern\nStartup XYZ, careers@xyz.in, AI Engineer\nTech Ltd, jobs@techltd.com"}
            style={{
              width: "100%", minHeight: 160, padding: "14px 16px",
              background: "rgba(0,0,0,0.2)", border: "1px solid var(--border)",
              borderRadius: 10, color: "var(--text-primary)", fontSize: 13,
              fontFamily: "monospace", lineHeight: 1.8, resize: "vertical",
            }}
          />

          <div style={{ display: "flex", gap: 12, marginTop: 16, alignItems: "center" }}>
            <button onClick={parseInput} disabled={!rawText.trim()} className="btn-gradient"
              style={{ padding: "10px 20px", fontSize: 13, display: "flex", alignItems: "center", gap: 6 }}>
              <FileText size={14} /> Parse List
            </button>

            <span style={{ color: "var(--text-muted)", fontSize: 12 }}>or</span>

            <label style={{
              padding: "10px 18px", fontSize: 13, display: "flex", alignItems: "center", gap: 6,
              background: "rgba(99,102,241,0.1)", border: "1px solid rgba(99,102,241,0.2)",
              borderRadius: 10, color: "#818cf8", cursor: "pointer", fontWeight: 500,
            }}>
              <Upload size={14} /> Upload CSV
              <input type="file" accept=".csv,.txt" style={{ display: "none" }} onChange={handleFileUpload} />
            </label>

            <span style={{ marginLeft: "auto", fontSize: 11, color: "var(--text-muted)" }}>
              Format: Company, Email, Job Title (one per line)
            </span>
          </div>
        </div>
      )}

      {/* Recipients Table */}
      {recipients.length > 0 && !results && (
        <div className="glass-card" style={{ marginBottom: 20, overflow: "hidden" }}>
          <div style={{ padding: "14px 20px", borderBottom: "1px solid var(--border)", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
            <span style={{ fontSize: 13, fontWeight: 600 }}>
              {selectedCount} of {recipients.length} selected
            </span>
            <div style={{ display: "flex", gap: 10 }}>
              <button onClick={() => { setRecipients([]); setRawText(""); }}
                style={{ fontSize: 12, padding: "6px 12px", background: "rgba(239,68,68,0.1)", border: "1px solid rgba(239,68,68,0.2)", borderRadius: 7, color: "#f87171", cursor: "pointer", display: "flex", alignItems: "center", gap: 4 }}>
                <Trash2 size={11} /> Clear
              </button>
              <button onClick={handleSendAll} disabled={sending || selectedCount === 0} className="btn-gradient"
                style={{ fontSize: 12, padding: "6px 16px", display: "flex", alignItems: "center", gap: 6, opacity: sending ? 0.7 : 1 }}>
                {sending ? <Loader2 size={12} className="animate-spin" /> : <Send size={12} />}
                {sending ? progress : `Send to ${selectedCount}`}
              </button>
            </div>
          </div>

          <div style={{ maxHeight: 400, overflowY: "auto" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th style={{ width: 40 }}>✓</th>
                  <th>Company</th>
                  <th>Email</th>
                  <th>Job Title</th>
                  <th style={{ width: 40 }}></th>
                </tr>
              </thead>
              <tbody>
                {recipients.map((r, i) => (
                  <tr key={i}>
                    <td>
                      <input type="checkbox" checked={r.selected} onChange={() => toggleRecipient(i)}
                        style={{ cursor: "pointer" }} />
                    </td>
                    <td style={{ fontSize: 13, fontWeight: 500 }}>{r.company}</td>
                    <td style={{ fontSize: 12, color: "#818cf8", fontFamily: "monospace" }}>{r.email}</td>
                    <td style={{ fontSize: 12, color: "var(--text-secondary)" }}>{r.job_title || "—"}</td>
                    <td>
                      <button onClick={() => removeRecipient(i)}
                        style={{ background: "none", border: "none", cursor: "pointer", color: "var(--text-muted)", padding: 4 }}>
                        <XCircle size={14} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Results */}
      {results && (
        <div className="glass-card" style={{ marginBottom: 20, overflow: "hidden" }}>
          <div style={{ padding: "14px 20px", borderBottom: "1px solid var(--border)", display: "flex", alignItems: "center", gap: 10 }}>
            <CheckCircle2 size={15} color="#22c55e" />
            <span style={{ fontSize: 13, fontWeight: 600 }}>
              Send Complete — {results.filter(r => r.status === "sent").length} sent,
              {" "}{results.filter(r => r.status === "skipped").length} skipped,
              {" "}{results.filter(r => r.status === "failed").length} failed
            </span>
            <button onClick={() => { setResults(null); setRecipients([]); setRawText(""); }}
              style={{ marginLeft: "auto", fontSize: 11, padding: "5px 12px", background: "rgba(99,102,241,0.1)", border: "1px solid rgba(99,102,241,0.2)", borderRadius: 7, color: "#818cf8", cursor: "pointer" }}>
              <Plus size={11} /> New Batch
            </button>
          </div>

          <div style={{ maxHeight: 400, overflowY: "auto", padding: "8px 0" }}>
            {results.map((r, i) => (
              <div key={i} style={{ display: "flex", alignItems: "center", gap: 10, padding: "6px 20px", background: i % 2 === 0 ? "transparent" : "rgba(255,255,255,0.01)" }}>
                {r.status === "sent" && <CheckCircle2 size={13} color="#22c55e" style={{ flexShrink: 0 }} />}
                {r.status === "skipped" && <Clock size={13} color="#fbbf24" style={{ flexShrink: 0 }} />}
                {r.status === "failed" && <XCircle size={13} color="#f87171" style={{ flexShrink: 0 }} />}

                <span style={{ fontSize: 12, fontWeight: 500, minWidth: 140 }}>{r.company}</span>
                <span style={{ fontSize: 11, color: "#818cf8", fontFamily: "monospace", minWidth: 180 }}>{r.email}</span>
                <span style={{ fontSize: 11, color: r.status === "sent" ? "#4ade80" : r.status === "skipped" ? "#fbbf24" : "#f87171" }}>
                  {r.status === "sent" ? "✓ Sent" : r.status === "skipped" ? `↩ ${r.reason}` : `✗ ${r.reason}`}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Instructions */}
      <div className="glass-card" style={{ padding: "18px 22px" }}>
        <h3 style={{ fontSize: 11, fontWeight: 600, color: "var(--text-muted)", marginBottom: 12, textTransform: "uppercase", letterSpacing: "0.1em" }}>
          How It Works
        </h3>
        <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          {[
            { step: "1", text: "Paste company names + HR emails (comma or tab separated, one per line)" },
            { step: "2", text: "Or upload a CSV file with columns: Company, Email, Job Title" },
            { step: "3", text: "Review the parsed list — deselect any you don't want to contact" },
            { step: "4", text: "Click Send — emails use your configured template from Email Settings" },
            { step: "5", text: "Already-contacted emails are automatically skipped (no duplicates)" },
          ].map((s) => (
            <div key={s.step} style={{ display: "flex", alignItems: "center", gap: 10 }}>
              <div style={{ width: 20, height: 20, borderRadius: "50%", background: "rgba(99,102,241,0.15)", border: "1px solid rgba(99,102,241,0.25)", display: "flex", alignItems: "center", justifyContent: "center", fontSize: 10, fontWeight: 700, color: "#818cf8", flexShrink: 0 }}>
                {s.step}
              </div>
              <p style={{ fontSize: 12, color: "var(--text-secondary)" }}>{s.text}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
