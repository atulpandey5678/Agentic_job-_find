"use client";
import { useEffect, useState, useCallback } from "react";
import { createClient } from "@/lib/supabase";
import { api } from "@/lib/api";
import { toast } from "sonner";
import {
  Mail, Save, Wifi, Upload, Trash2,
  Loader2, CheckCircle, AlertCircle, FileText,
  Eye, EyeOff, Plus,
} from "lucide-react";

interface Settings {
  gmail_address: string;
  app_password: string;
  your_name: string;
  subject_template: string;
  body_template: string;
}

interface Attachment {
  id: string;
  filename: string;
  mime_type: string;
  created_at: string;
}

const DEFAULT_SUBJECT = "Application for {{job_title}} at {{company}}";
const DEFAULT_BODY = `Dear Hiring Team,

I am writing to express my interest in the {{job_title}} position at {{company}}{{#if location}} ({{location}}){{/if}}.

Please find my resume and relevant documents attached for your review.

I am enthusiastic about the opportunity and believe my skills align well with the role. I would welcome the chance to discuss my application further.

Best regards,
{{your_name}}`;

export default function EmailSettingsPage() {
  const [userId, setUserId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [connected, setConnected] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [uploadingFile, setUploadingFile] = useState(false);

  const [settings, setSettings] = useState<Settings>({
    gmail_address: "",
    app_password: "",
    your_name: "",
    subject_template: DEFAULT_SUBJECT,
    body_template: DEFAULT_BODY,
  });

  const [attachments, setAttachments] = useState<Attachment[]>([]);
  const supabase = createClient();

  useEffect(() => {
    supabase.auth.getUser().then(({ data }) => {
      if (data.user) setUserId(data.user.id);
    });
  }, []);

  const loadSettings = useCallback(async () => {
    if (!userId) return;
    setLoading(true);
    try {
      const res = await api.emailSettings.get(userId) as any;
      if (res.data) {
        setSettings({
          gmail_address: res.data.gmail_address || "",
          app_password: res.data.app_password || "",  // will be masked
          your_name: res.data.your_name || "",
          subject_template: res.data.subject_template || DEFAULT_SUBJECT,
          body_template: res.data.body_template || DEFAULT_BODY,
        });
        setConnected(true);
      }
    } catch { }
    try {
      const attRes = await api.emailSettings.listAttachments(userId) as any;
      setAttachments(attRes.data || []);
    } catch { }
    setLoading(false);
  }, [userId]);

  useEffect(() => {
    if (userId) loadSettings();
  }, [userId, loadSettings]);

  const handleSave = async () => {
    if (!userId) return;
    if (!settings.gmail_address.includes("@gmail.com")) {
      toast.error("Must be a Gmail address");
      return;
    }
    const pw = settings.app_password.replace(/\s/g, "");
    if (!pw.startsWith("••") && pw.length < 16) {
      toast.error("App Password must be 16 characters");
      return;
    }
    setSaving(true);
    try {
      await api.emailSettings.save(userId, settings);
      toast.success("Settings saved!");
      setConnected(true);
      await loadSettings();
    } catch (err: any) {
      toast.error(err.message || "Save failed");
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async () => {
    if (!userId) return;
    setTesting(true);
    try {
      const res = await api.emailSettings.test(userId) as any;
      toast.success(res.message || "Connection successful!");
      setConnected(true);
    } catch (err: any) {
      toast.error(err.message || "Connection test failed");
    } finally {
      setTesting(false);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !userId) return;
    setUploadingFile(true);
    try {
      await api.emailSettings.uploadAttachment(userId, file);
      toast.success(`${file.name} uploaded`);
      const attRes = await api.emailSettings.listAttachments(userId) as any;
      setAttachments(attRes.data || []);
    } catch (err: any) {
      toast.error(err.message || "Upload failed");
    } finally {
      setUploadingFile(false);
      e.target.value = "";
    }
  };

  const handleDeleteAttachment = async (id: string, name: string) => {
    if (!userId) return;
    try {
      await api.emailSettings.deleteAttachment(userId, id);
      setAttachments((prev) => prev.filter((a) => a.id !== id));
      toast.success(`${name} removed`);
    } catch (err: any) {
      toast.error(err.message || "Delete failed");
    }
  };

  if (loading) {
    return (
      <div style={{ display: "flex", alignItems: "center", justifyContent: "center", minHeight: 300 }}>
        <Loader2 size={28} className="animate-spin" color="#818cf8" />
      </div>
    );
  }

  const VARS = ["{{company}}", "{{job_title}}", "{{location}}", "{{your_name}}"];

  return (
    <div style={{ maxWidth: 760, margin: "0 auto" }}>
      {/* Header */}
      <div style={{ marginBottom: 28 }}>
        <h1 style={{ fontSize: 26, fontWeight: 700, marginBottom: 6 }}>Email Settings</h1>
        <p style={{ color: "var(--text-secondary)", fontSize: 14 }}>
          Configure your Gmail to send application emails directly from the dashboard.
        </p>
      </div>

      {/* Gmail Setup */}
      <div className="glass-card" style={{ padding: "24px 28px", marginBottom: 20 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 20 }}>
          <Mail size={18} color="#818cf8" />
          <h2 style={{ fontSize: 16, fontWeight: 600 }}>Gmail Configuration</h2>
          {connected && (
            <span style={{ marginLeft: "auto", display: "flex", alignItems: "center", gap: 5, fontSize: 12, color: "#22c55e", fontWeight: 500 }}>
              <CheckCircle size={13} /> Connected
            </span>
          )}
        </div>

        {/* Instructions */}
        <div style={{ padding: "12px 16px", background: "rgba(99,102,241,0.06)", border: "1px solid rgba(99,102,241,0.15)", borderRadius: 10, marginBottom: 20 }}>
          <p style={{ fontSize: 13, fontWeight: 600, color: "#818cf8", marginBottom: 6 }}>How to get your App Password:</p>
          <ol style={{ fontSize: 12, color: "var(--text-secondary)", lineHeight: 1.8, paddingLeft: 18 }}>
            <li>Go to <strong style={{ color: "white" }}>myaccount.google.com → Security</strong></li>
            <li>Enable <strong style={{ color: "white" }}>2-Step Verification</strong> if not already on</li>
            <li>Search for <strong style={{ color: "white" }}>App Passwords</strong> in the search bar</li>
            <li>Create a new App Password → Select app: Mail → copy the 16-char code</li>
            <li>Paste it below (spaces are ignored)</li>
          </ol>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 14 }}>
            <div>
              <label style={{ display: "block", fontSize: 12, fontWeight: 500, color: "var(--text-secondary)", marginBottom: 6 }}>Your Name</label>
              <input
                className="input-dark"
                placeholder="e.g. Atul Sharma"
                value={settings.your_name}
                onChange={(e) => setSettings({ ...settings, your_name: e.target.value })}
              />
            </div>
            <div>
              <label style={{ display: "block", fontSize: 12, fontWeight: 500, color: "var(--text-secondary)", marginBottom: 6 }}>Gmail Address</label>
              <input
                className="input-dark"
                type="email"
                placeholder="you@gmail.com"
                value={settings.gmail_address}
                onChange={(e) => setSettings({ ...settings, gmail_address: e.target.value })}
              />
            </div>
          </div>

          <div>
            <label style={{ display: "block", fontSize: 12, fontWeight: 500, color: "var(--text-secondary)", marginBottom: 6 }}>
              Gmail App Password <span style={{ color: "var(--text-muted)", fontWeight: 400 }}>(16 characters)</span>
            </label>
            <div style={{ position: "relative" }}>
              <input
                className="input-dark"
                type={showPassword ? "text" : "password"}
                placeholder="xxxx xxxx xxxx xxxx"
                value={settings.app_password}
                onChange={(e) => setSettings({ ...settings, app_password: e.target.value })}
                style={{ paddingRight: 44 }}
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                style={{ position: "absolute", right: 12, top: "50%", transform: "translateY(-50%)", background: "none", border: "none", cursor: "pointer", color: "var(--text-muted)" }}
              >
                {showPassword ? <EyeOff size={15} /> : <Eye size={15} />}
              </button>
            </div>
          </div>

          <div style={{ display: "flex", gap: 10 }}>
            <button onClick={handleSave} disabled={saving} className="btn-gradient"
              style={{ padding: "10px 20px", fontSize: 13, display: "flex", alignItems: "center", gap: 6 }}>
              {saving ? <Loader2 size={14} className="animate-spin" /> : <Save size={14} />}
              {saving ? "Saving…" : "Save Settings"}
            </button>
            <button onClick={handleTest} disabled={testing || !connected}
              style={{ padding: "10px 20px", fontSize: 13, display: "flex", alignItems: "center", gap: 6, background: "rgba(34,197,94,0.1)", border: "1px solid rgba(34,197,94,0.25)", borderRadius: 10, color: "#22c55e", cursor: "pointer", fontWeight: 600, opacity: (!connected || testing) ? 0.6 : 1 }}>
              {testing ? <Loader2 size={14} className="animate-spin" /> : <Wifi size={14} />}
              {testing ? "Testing…" : "Test Connection"}
            </button>
          </div>
        </div>
      </div>

      {/* Email Template */}
      <div className="glass-card" style={{ padding: "24px 28px", marginBottom: 20 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 16 }}>
          <FileText size={18} color="#f59e0b" />
          <h2 style={{ fontSize: 16, fontWeight: 600 }}>Email Template</h2>
        </div>

        {/* Variable chips */}
        <div style={{ marginBottom: 14 }}>
          <p style={{ fontSize: 11, color: "var(--text-muted)", fontWeight: 600, textTransform: "uppercase", letterSpacing: "0.08em", marginBottom: 8 }}>
            Available variables (auto-filled per job)
          </p>
          <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
            {VARS.map((v) => (
              <span key={v} style={{ padding: "3px 10px", borderRadius: 100, fontSize: 11, fontWeight: 600, background: "rgba(245,158,11,0.1)", color: "#f59e0b", border: "1px solid rgba(245,158,11,0.25)" }}>
                {v}
              </span>
            ))}
          </div>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          <div>
            <label style={{ display: "block", fontSize: 12, fontWeight: 500, color: "var(--text-secondary)", marginBottom: 6 }}>Subject</label>
            <input
              className="input-dark"
              value={settings.subject_template}
              onChange={(e) => setSettings({ ...settings, subject_template: e.target.value })}
              placeholder="Application for {{job_title}} at {{company}}"
            />
          </div>

          <div>
            <label style={{ display: "block", fontSize: 12, fontWeight: 500, color: "var(--text-secondary)", marginBottom: 6 }}>
              Body <span style={{ color: "var(--text-muted)", fontWeight: 400 }}>(plain text)</span>
            </label>
            <textarea
              className="input-dark"
              rows={12}
              value={settings.body_template}
              onChange={(e) => setSettings({ ...settings, body_template: e.target.value })}
              style={{ resize: "vertical", fontFamily: "inherit", lineHeight: 1.7 }}
            />
          </div>

          <button onClick={handleSave} disabled={saving} className="btn-gradient"
            style={{ padding: "10px 20px", fontSize: 13, display: "flex", alignItems: "center", gap: 6, alignSelf: "flex-start" }}>
            {saving ? <Loader2 size={14} className="animate-spin" /> : <Save size={14} />}
            {saving ? "Saving…" : "Save Template"}
          </button>
        </div>
      </div>

      {/* Attachments */}
      <div className="glass-card" style={{ padding: "24px 28px" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 16 }}>
          <Upload size={18} color="#22c55e" />
          <h2 style={{ fontSize: 16, fontWeight: 600 }}>Attachments</h2>
          <span style={{ fontSize: 12, color: "var(--text-muted)", marginLeft: 4 }}>
            Attached to every email you send
          </span>
        </div>

        {/* Upload button */}
        <label style={{ display: "inline-flex", alignItems: "center", gap: 8, padding: "9px 18px", background: "rgba(34,197,94,0.1)", border: "1px solid rgba(34,197,94,0.25)", borderRadius: 10, color: "#22c55e", cursor: "pointer", fontSize: 13, fontWeight: 600, marginBottom: 16 }}>
          {uploadingFile ? <Loader2 size={14} className="animate-spin" /> : <Plus size={14} />}
          {uploadingFile ? "Uploading…" : "Upload File"}
          <input type="file" style={{ display: "none" }} onChange={handleFileUpload} accept=".pdf,.doc,.docx,.txt,.png,.jpg" />
        </label>

        {/* Attachment list */}
        {attachments.length === 0 ? (
          <p style={{ fontSize: 13, color: "var(--text-muted)" }}>No attachments yet. Upload your resume PDF here.</p>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {attachments.map((att) => (
              <div key={att.id} style={{ display: "flex", alignItems: "center", gap: 12, padding: "10px 14px", background: "rgba(255,255,255,0.03)", border: "1px solid var(--border)", borderRadius: 9 }}>
                <FileText size={16} color="#818cf8" />
                <div style={{ flex: 1 }}>
                  <p style={{ fontSize: 13, fontWeight: 500 }}>{att.filename}</p>
                  <p style={{ fontSize: 11, color: "var(--text-muted)" }}>{att.mime_type}</p>
                </div>
                <button
                  onClick={() => handleDeleteAttachment(att.id, att.filename)}
                  style={{ background: "rgba(239,68,68,0.1)", border: "1px solid rgba(239,68,68,0.2)", borderRadius: 6, padding: "5px 8px", cursor: "pointer", color: "#ef4444" }}>
                  <Trash2 size={13} />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
