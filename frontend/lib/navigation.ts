/** Only allow same-site relative paths as post-login redirects. */
export function safeNext(next: string | undefined | null): string | null {
  return next && next.startsWith("/") && !next.startsWith("//") ? next : null;
}
