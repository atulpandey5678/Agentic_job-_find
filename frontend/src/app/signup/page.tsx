"use client";
import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { createClient } from "@/lib/supabase";
import { toast } from "sonner";
import { Zap, Eye, EyeOff, Loader2, CheckCircle } from "lucide-react";

const BACKEND = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8000";

export default function SignupPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [done, setDone] = useState(false);
  const router = useRouter();
  const supabase = createClient();

  const handleSignup = async (e: React.FormEvent) => {
    e.preventDefault();

    if (password.length < 6) {
      toast.error("Password must be at least 6 characters");
      return;
    }
    if (password !== confirm) {
      toast.error("Passwords do not match");
      return;
    }

    setLoading(true);
    try {
      // ── Call our backend (uses Supabase Admin API — no email rate limit) ──
      const res = await fetch(`${BACKEND}/auth/signup`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: email.trim().toLowerCase(), password }),
      });

      const data = await res.json();

      if (!res.ok) {
        const msg = data.detail || data.message || "Signup failed";
        if (res.status === 409) {
          toast.error("Email already registered — sign in instead");
        } else {
          toast.error(msg);
        }
        return;
      }

      // If backend returned a session → store it in Supabase client
      if (data.session?.access_token) {
        await supabase.auth.setSession({
          access_token: data.session.access_token,
          refresh_token: data.session.refresh_token,
        });
        toast.success("Account created! Welcome to CareerAI 🎉");
        router.refresh();
        router.push("/dashboard");
      } else {
        // Created but no session — show success + go to login
        setDone(true);
      }
    } catch (err: any) {
      const msg = err.message || "";
      if (msg.includes("fetch") || msg.includes("Failed")) {
        toast.error("Cannot reach backend server — is it running on port 8000?");
      } else {
        toast.error(msg || "Signup failed");
      }
    } finally {
      setLoading(false);
    }
  };

  if (done) {
    return (
      <div className="grid-bg" style={{ minHeight: "100vh", display: "flex", alignItems: "center", justifyContent: "center", padding: 24 }}>
        <div className="glass-card animate-fade-in" style={{ width: "100%", maxWidth: 420, padding: "40px 36px", textAlign: "center" }}>
          <div style={{ width: 56, height: 56, borderRadius: 16, background: "rgba(34,197,94,0.12)", border: "1px solid rgba(34,197,94,0.3)", display: "flex", alignItems: "center", justifyContent: "center", margin: "0 auto 20px" }}>
            <CheckCircle size={28} color="#22c55e" />
          </div>
          <h1 style={{ fontSize: 20, fontWeight: 700, marginBottom: 10 }}>Account Created!</h1>
          <p style={{ color: "var(--text-secondary)", fontSize: 14, lineHeight: 1.6, marginBottom: 24 }}>
            Your account for <strong style={{ color: "white" }}>{email}</strong> is ready. Sign in to continue.
          </p>
          <Link href="/login" style={{ display: "inline-block", padding: "11px 28px", background: "var(--gradient-brand)", borderRadius: 10, color: "white", textDecoration: "none", fontSize: 14, fontWeight: 600 }}>
            Sign In →
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="grid-bg" style={{ minHeight: "100vh", display: "flex", alignItems: "center", justifyContent: "center", padding: 24 }}>
      <div style={{ position: "absolute", top: "30%", left: "50%", transform: "translateX(-50%)", width: 500, height: 500, background: "radial-gradient(circle, rgba(139,92,246,0.1) 0%, transparent 70%)", pointerEvents: "none" }} />

      <div className="glass-card animate-fade-in" style={{ width: "100%", maxWidth: 420, padding: "40px 36px", position: "relative" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 32, justifyContent: "center" }}>
          <div style={{ width: 40, height: 40, borderRadius: 12, background: "var(--gradient-brand)", display: "flex", alignItems: "center", justifyContent: "center" }}>
            <Zap size={20} color="white" />
          </div>
          <span style={{ fontFamily: "Space Grotesk", fontWeight: 700, fontSize: 20 }}>CareerAI</span>
        </div>

        <h1 style={{ fontSize: 22, fontWeight: 700, textAlign: "center", marginBottom: 8 }}>Create your account</h1>
        <p style={{ color: "var(--text-secondary)", textAlign: "center", fontSize: 14, marginBottom: 32 }}>
          Free forever · No email verification needed
        </p>

        <form onSubmit={handleSignup} style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <div>
            <label style={{ display: "block", fontSize: 13, fontWeight: 500, marginBottom: 6, color: "var(--text-secondary)" }}>Email</label>
            <input
              id="signup-email" type="email" className="input-dark"
              placeholder="you@example.com" value={email}
              onChange={(e) => setEmail(e.target.value)} required autoComplete="email"
            />
          </div>

          <div>
            <label style={{ display: "block", fontSize: 13, fontWeight: 500, marginBottom: 6, color: "var(--text-secondary)" }}>Password</label>
            <div style={{ position: "relative" }}>
              <input
                id="signup-password" type={showPassword ? "text" : "password"} className="input-dark"
                placeholder="Min 6 characters" value={password}
                onChange={(e) => setPassword(e.target.value)} required autoComplete="new-password"
                style={{ paddingRight: 44 }}
              />
              <button type="button" onClick={() => setShowPassword(!showPassword)}
                style={{ position: "absolute", right: 14, top: "50%", transform: "translateY(-50%)", background: "none", border: "none", cursor: "pointer", color: "var(--text-muted)" }}>
                {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
              </button>
            </div>
          </div>

          <div>
            <label style={{ display: "block", fontSize: 13, fontWeight: 500, marginBottom: 6, color: "var(--text-secondary)" }}>Confirm Password</label>
            <input
              id="signup-confirm" type="password" className="input-dark"
              placeholder="Re-enter password" value={confirm}
              onChange={(e) => setConfirm(e.target.value)} required autoComplete="new-password"
            />
          </div>

          <button id="signup-submit" type="submit" className="btn-gradient" disabled={loading}
            style={{ marginTop: 8, display: "flex", alignItems: "center", justifyContent: "center", gap: 8, opacity: loading ? 0.7 : 1 }}>
            {loading ? <><Loader2 size={16} className="animate-spin" /> Creating account...</> : "Create Account"}
          </button>
        </form>

        <div style={{ marginTop: 24, textAlign: "center" }}>
          <p style={{ fontSize: 13, color: "var(--text-secondary)" }}>
            Already have an account?{" "}
            <Link href="/login" style={{ color: "#818cf8", fontWeight: 500, textDecoration: "none" }}>Sign in</Link>
          </p>
        </div>
      </div>
    </div>
  );
}
