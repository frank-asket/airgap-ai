import { NextRequest, NextResponse } from "next/server";

import {
  STATE_COOKIE,
  VERIFIER_COOKIE,
  applyTokens,
  oidcConfig,
  oidcEndpoints,
} from "@/lib/auth";

interface TokenResponse {
  access_token?: string;
  refresh_token?: string;
  id_token?: string;
}

export async function GET(request: NextRequest) {
  const error = request.nextUrl.searchParams.get("error");
  if (error) {
    return NextResponse.redirect(new URL("/?error=signin_failed", request.url));
  }

  const state = request.nextUrl.searchParams.get("state");
  const code = request.nextUrl.searchParams.get("code");
  const savedState = request.cookies.get(STATE_COOKIE)?.value;
  const verifier = request.cookies.get(VERIFIER_COOKIE)?.value;
  if (!state || !code || !savedState || state !== savedState || !verifier) {
    return NextResponse.redirect(new URL("/?error=signin_failed", request.url));
  }

  const config = oidcConfig();
  const endpoints = oidcEndpoints();
  const redirectUri = new URL("/api/auth/callback", request.nextUrl.origin).toString();

  const form = new URLSearchParams({
    grant_type: "authorization_code",
    client_id: config.clientId,
    code,
    redirect_uri: redirectUri,
    code_verifier: verifier,
  });

  let tokenResponse: Response;
  try {
    tokenResponse = await fetch(endpoints.token, {
      method: "POST",
      headers: { "content-type": "application/x-www-form-urlencoded" },
      body: form,
      cache: "no-store",
    });
  } catch {
    return NextResponse.redirect(new URL("/?error=signin_failed", request.url));
  }
  if (!tokenResponse.ok) {
    return NextResponse.redirect(new URL("/?error=signin_failed", request.url));
  }
  const tokens = (await tokenResponse.json()) as TokenResponse;
  if (!tokens.access_token) {
    return NextResponse.redirect(new URL("/?error=signin_failed", request.url));
  }

  const response = NextResponse.redirect(new URL("/", request.url));
  response.cookies.delete(STATE_COOKIE);
  response.cookies.delete(VERIFIER_COOKIE);
  applyTokens(response, {
    accessToken: tokens.access_token,
    refreshToken: tokens.refresh_token ?? null,
    idToken: tokens.id_token ?? null,
  });
  return response;
}
