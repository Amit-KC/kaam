import { NextResponse, type NextRequest } from "next/server";

// Route guard. `kaam_session` is a non-secret hint cookie (the user's role) that the API sets
// alongside the httpOnly tokens. It only decides where to send people; the API still checks the
// real token on every request, so a forged hint gets a redirect loop to /login at worst.
const SESSION_COOKIE = "kaam_session";

const CUSTOMER_ONLY = ["/dashboard", "/bookings", "/profile"];
const AUTH_PAGES = ["/login", "/register"];

function homeFor(role: string | undefined) {
  return role === "ADMIN" ? "/admin" : "/dashboard";
}

function matches(pathname: string, prefixes: string[]) {
  return prefixes.some((p) => pathname === p || pathname.startsWith(`${p}/`));
}

export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const role = request.cookies.get(SESSION_COOKIE)?.value;
  const signedIn = role === "ADMIN" || role === "CUSTOMER";
  const isBookingFlow = /^\/services\/[^/]+\/book\/?$/.test(pathname);

  const redirect = (path: string, params?: Record<string, string>) => {
    const url = request.nextUrl.clone();
    url.pathname = path;
    url.search = params ? `?${new URLSearchParams(params)}` : "";
    return NextResponse.redirect(url);
  };

  if (pathname === "/") return redirect(signedIn ? homeFor(role) : "/services");

  if (matches(pathname, AUTH_PAGES)) {
    return signedIn ? redirect(homeFor(role)) : NextResponse.next();
  }

  const needsAdmin = matches(pathname, ["/admin"]);
  const needsCustomer = matches(pathname, CUSTOMER_ONLY) || isBookingFlow;

  if ((needsAdmin || needsCustomer) && !signedIn) {
    return redirect("/login", { next: `${pathname}${search}` });
  }
  if (needsAdmin && role !== "ADMIN") return redirect("/dashboard", { notice: "admin-only" });
  if (needsCustomer && role === "ADMIN") return redirect("/admin");

  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!api|_next/static|_next/image|favicon.ico|.*\\..*).*)"],
};
