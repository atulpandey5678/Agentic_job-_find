"use client";

export default function SetupBanner() {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL || "";
  const isConfigured = url.startsWith("http") && !url.includes("your_supabase");
  
  if (isConfigured) return null;

  return (
    <div style={{
      position: "fixed", top: 0, left: 0, right: 0, zIndex: 9999,
      background: "rgba(245,158,11,0.12)", borderBottom: "1px solid rgba(245,158,11,0.3)",
      padding: "10px 20px", display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap",
    }}>
      <span style={{ fontSize: 15 }}>⚙️</span>
      <span style={{ fontSize: 13, color: "#f59e0b", fontWeight: 500, flex: 1 }}>
        <strong>Setup Required:</strong> Add your Supabase URL and keys to{" "}
        <code style={{ background: "rgba(245,158,11,0.15)", padding: "1px 6px", borderRadius: 4, fontSize: 12 }}>
          frontend/.env.local
        </code>{" "}
        and{" "}
        <code style={{ background: "rgba(245,158,11,0.15)", padding: "1px 6px", borderRadius: 4, fontSize: 12 }}>
          backend/.env
        </code>
        , then restart the servers. See README.md for instructions.
      </span>
    </div>
  );
}
