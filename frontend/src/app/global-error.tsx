"use client";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <html lang="en">
      <body style={{ background: "#0a0a0f", color: "#f0f0f5", fontFamily: "Inter, sans-serif", display: "flex", alignItems: "center", justifyContent: "center", minHeight: "100vh", flexDirection: "column", gap: 16, padding: 24, textAlign: "center" }}>
        <div style={{ fontSize: 52, marginBottom: 8 }}>⚠️</div>
        <h2 style={{ fontSize: 22, fontWeight: 700 }}>Something went wrong</h2>
        <p style={{ color: "#9090aa", fontSize: 14, maxWidth: 340 }}>
          {error.message || "An unexpected error occurred. Please try again."}
        </p>
        <button
          onClick={reset}
          style={{ marginTop: 8, padding: "11px 28px", background: "linear-gradient(135deg, #6366f1, #8b5cf6)", border: "none", borderRadius: 10, color: "white", fontWeight: 600, fontSize: 14, cursor: "pointer" }}
        >
          Try Again
        </button>
      </body>
    </html>
  );
}
