import Link from "next/link";

export default function NotFound() {
  return (
    <div className="grid-bg" style={{ minHeight: "100vh", display: "flex", alignItems: "center", justifyContent: "center", flexDirection: "column", gap: 16, textAlign: "center", padding: 24 }}>
      <div style={{ fontSize: 72, lineHeight: 1 }}>404</div>
      <h1 style={{ fontSize: 24, fontWeight: 700 }}>Page Not Found</h1>
      <p style={{ color: "var(--text-secondary)", fontSize: 15, maxWidth: 340 }}>
        The page you&apos;re looking for doesn&apos;t exist or has been moved.
      </p>
      <Link href="/" className="btn-gradient" style={{ textDecoration: "none", padding: "11px 28px", borderRadius: 10, fontSize: 14, display: "inline-block", marginTop: 8 }}>
        Go Home
      </Link>
    </div>
  );
}
