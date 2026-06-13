import { createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";

export async function proxy(request: NextRequest) {
  const supabaseUrl = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const supabaseKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;

  // If Supabase env vars not set, pass all requests through
  if (
    !supabaseUrl ||
    !supabaseKey ||
    supabaseUrl.includes("your_supabase") ||
    !supabaseUrl.startsWith("http")
  ) {
    return NextResponse.next({ request });
  }

  let supabaseResponse = NextResponse.next({ request });

  const supabase = createServerClient(supabaseUrl, supabaseKey, {
    cookies: {
      getAll() {
        return request.cookies.getAll();
      },
      setAll(cookiesToSet) {
        cookiesToSet.forEach(({ name, value }) =>
          request.cookies.set(name, value)
        );
        supabaseResponse = NextResponse.next({ request });
        cookiesToSet.forEach(({ name, value, options }) =>
          supabaseResponse.cookies.set(name, value, options)
        );
      },
    },
  });

  const protectedPaths = ["/dashboard", "/upload", "/search", "/profile"];
  const isProtected = protectedPaths.some((p) =>
    request.nextUrl.pathname.startsWith(p)
  );
  const isAuthPage =
    request.nextUrl.pathname === "/login" ||
    request.nextUrl.pathname === "/signup";

  // Only run auth check for routes that need it
  if (!isProtected && !isAuthPage) {
    return supabaseResponse;
  }

  let user = null;
  try {
    // getUser() validates the JWT with the Supabase server.
    // If Supabase is down/misconfigured, we fail OPEN (allow through)
    // so users aren't permanently locked out.
    const { data, error } = await supabase.auth.getUser();
    if (!error) {
      user = data.user;
    }
    // If error (e.g. email provider disabled, network down) → user stays null
    // Protected routes will redirect to login, auth pages will render normally
  } catch {
    // Network error or Supabase outage — fail open for auth pages,
    // fail closed for protected routes (safer)
  }

  // Redirect unauthenticated users away from protected pages
  if (isProtected && !user) {
    const loginUrl = request.nextUrl.clone();
    loginUrl.pathname = "/login";
    // Preserve intended destination so we can redirect back after login
    loginUrl.searchParams.set("next", request.nextUrl.pathname);
    return NextResponse.redirect(loginUrl);
  }

  // Redirect already-logged-in users away from login/signup
  if (isAuthPage && user) {
    // Check if there's a "next" param to redirect to
    const next = request.nextUrl.searchParams.get("next") || "/dashboard";
    const destUrl = request.nextUrl.clone();
    destUrl.pathname = next;
    destUrl.searchParams.delete("next");
    return NextResponse.redirect(destUrl);
  }

  return supabaseResponse;
}

export const config = {
  matcher: [
    "/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp)$).*)",
  ],
};
