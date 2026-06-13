import type { Metadata } from "next";
import "./globals.css";
import { Toaster } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import SetupBanner from "@/components/SetupBanner";


export const metadata: Metadata = {
  title: "CareerAI — AI-Powered Job Discovery",
  description:
    "Upload your resume, discover matching jobs, get AI-powered match scores, and find recruiter contacts — all in one place.",
  keywords: "job discovery, resume matching, AI career assistant, internship finder",
  openGraph: {
    title: "CareerAI — AI-Powered Job Discovery",
    description: "Find your perfect job with AI-powered resume matching",
    type: "website",
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=Space+Grotesk:wght@400;500;600;700&display=swap"
          rel="stylesheet"
        />
      </head>
      <body>
        <SetupBanner />
        <TooltipProvider>
          {children}
          <Toaster
            theme="dark"
            position="bottom-right"
            toastOptions={{
              style: {
                background: "#13131f",
                border: "1px solid rgba(255,255,255,0.08)",
                color: "#f0f0f5",
              },
            }}
          />
        </TooltipProvider>
      </body>
    </html>
  );
}

