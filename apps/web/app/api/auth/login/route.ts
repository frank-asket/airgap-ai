import { NextRequest, NextResponse } from "next/server";

import {
  STATE_COOKIE,
  VERIFIER_COOKIE,
  cookieOptions,
  createPkcePair,
  createState,
  oidcConfig,
  oidcEndpoints,
} from "@/lib/auth";

export async function GET(request: NextRequest) {
  const config = oidcConfig();
  const endpoints = oidcEndpoints();
  const { verifier, challenge } = createPkcePair();
  const state = createState();
  const redirectUri = new URL("/api/auth/callback", request.nextUrl.origin).toString();

  const authorizeUrl = new URL(endpoints.authorize);
  authorizeUrl.searchParams.set("client_id", config.clientId);
  authorizeUrl.searchParams.set("redirect_uri", redirectUri);
  authorizeUrl.searchParams.set("response_type", "code");
  authorizeUrl.searchParams.set("scope", "openid profile email");
  authorizeUrl.searchParams.set("state", state);
  authorizeUrl.searchParams.set("code_challenge", challenge);
  authorizeUrl.searchParams.set("code_challenge_method", "S256");

  const response = NextResponse.redirect(authorizeUrl);
  response.cookies.set(STATE_COOKIE, state, cookieOptions(600));
  response.cookies.set(VERIFIER_COOKIE, verifier, cookieOptions(600));
  return response;
}
