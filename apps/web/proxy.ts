import { NextResponse, type NextRequest } from "next/server";

import {
  ACCESS_TOKEN_COOKIE,
  ID_TOKEN_COOKIE,
  REFRESH_TOKEN_COOKIE,
  applyTokens,
  clearAuthCookies,
  refreshTokens,
  sessionFromToken,
} from "@/lib/auth";

function unauthenticated(request: NextRequest, expired: boolean) {
  const pathname = request.nextUrl.pathname;
  if (pathname === "/api/session") {
    const response = NextResponse.next();
    if (expired) {
      clearAuthCookies(response);
    }
    return response;
  }
  if (pathname.startsWith("/api/")) {
    const response = NextResponse.json(
      { detail: expired ? "Session expired. Sign in again." : "Sign in is required" },
      { status: 401 },
    );
    if (expired) {
      clearAuthCookies(response);
    }
    return response;
  }
  const response = NextResponse.next();
  if (expired) {
    clearAuthCookies(response);
  }
  return response;
}

export async function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  if (pathname.startsWith("/api/auth/")) {
    return NextResponse.next();
  }

  const accessToken = request.cookies.get(ACCESS_TOKEN_COOKIE)?.value;
  if (accessToken && sessionFromToken(accessToken)) {
    return NextResponse.next();
  }

  const refreshToken = request.cookies.get(REFRESH_TOKEN_COOKIE)?.value;
  if (!refreshToken) {
    return unauthenticated(request, false);
  }

  const tokens = await refreshTokens(refreshToken);
  if (!tokens) {
    return unauthenticated(request, true);
  }

  request.cookies.set(ACCESS_TOKEN_COOKIE, tokens.accessToken);
  if (tokens.refreshToken) {
    request.cookies.set(REFRESH_TOKEN_COOKIE, tokens.refreshToken);
  }
  if (tokens.idToken) {
    request.cookies.set(ID_TOKEN_COOKIE, tokens.idToken);
  }
  const response = NextResponse.next({ request });
  applyTokens(response, tokens);
  return response;
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
