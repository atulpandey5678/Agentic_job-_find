"use client";
import { useEffect, useState } from "react";

type Status = "checking" | "online" | "offline";

export default function BackendStatus() {
  const [status, setStatus] = useState<Status>("checking");
  const backendUrl = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8000";

  const check = async () => {
    setStatus("checking");
    try {
      const res = await fetch(`${backendUrl}/health`, { signal: AbortSignal.timeout(4000) });
      setStatus(res.ok ? "online" : "offline");
    } catch {
      setStatus("offline");
    }
  };

  useEffect(() => {
    check();
    const interval = setInterval(check, 30000);
    return () => clearInterval(interval);
  }, []);

  const config = {
    checking: { color: "#f59e0b", label: "Checking...", dot: "rgba(245,158,11,0.5)" },
    online: { color: "#22c55e", label: "Backend Online", dot: "#22c55e" },
    offline: { color: "#ef4444", label: "Backend Offline", dot: "#ef4444" },
  }[status];

  return (
    <button
      onClick={check}
      title="Click to recheck backend status"
      style={{
        display: "flex", alignItems: "center", gap: 8,
        padding: "8px 12px", borderRadius: 8, width: "100%",
        background: "none", border: `1px solid ${config.color}22`,
        cursor: "pointer", transition: "all 0.2s",
      }}
    >
      <span style={{
        width: 7, height: 7, borderRadius: "50%",
        background: config.dot, flexShrink: 0,
        boxShadow: status === "online" ? `0 0 6px ${config.dot}` : "none",
        animation: status === "checking" ? "pulse 1s infinite" : "none",
      }} />
      <span style={{ fontSize: 11, color: config.color, fontWeight: 500 }}>
        {config.label}
      </span>
      <style>{`@keyframes pulse { 0%,100%{opacity:1} 50%{opacity:0.4} }`}</style>
    </button>
  );
}
