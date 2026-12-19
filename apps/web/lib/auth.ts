import { createHash, randomBytes } from "node:crypto";
import { cookies } from "next/headers";
import type { NextResponse } from "next/server";

export const ACCESS_TOKEN_COOKIE = "airgap_access_token";
export const ID_TOKEN_COOKIE = "airgap_id_token";
export const REFRESH_TOKEN_COOKIE = "airgap_refresh_token";
export const STATE_COOKIE = "airgap_oidc_state";
export const VERIFIER_COOKIE = "airgap_oidc_verifier";

const REFRESH_FALLBACK_MAX_AGE = 7 * 24 * 60 * 60;

export interface Session {
  subject: string;
  name: string | null;
  email: string | null;
  workspaceId: string;
  roles: string[];
  expiresAt: number;
}

export interface TokenSet {
  accessToken: string;
  refreshToken: string | null;
  idToken: string | null;
}

interface TokenResponse {
  access_token?: string;
  refresh_token?: string;
  id_token?: string;
}

interface JwtClaims {
  sub?: unknown;
  name?: unknown;
  email?: unknown;
  preferred_username?: unknown;
  workspace_id?: unknown;
  roles?: unknown;
  exp?: unknown;
}

export function oidcConfig() {
  return {
    issuer: (
      process.env.OIDC_ISSUER ?? "http://localhost:8080/realms/airgap"
    ).replace(/\/$/, ""),
    clientId: process.env.OIDC_CLIENT_ID ?? "airgap-api",
    apiUrl: (process.env.AIRGAP_API_URL ?? "http://localhost:8000").replace(
      /\/$/,
      "",
    ),
  };
}

export function oidcEndpoints() {
  const { issuer } = oidcConfig();
  return {
    authorize: `${issuer}/protocol/openid-connect/auth`,
    token: `${issuer}/protocol/openid-connect/token`,
    logout: `${issuer}/protocol/openid-connect/logout`,
  };
}

export function createPkcePair() {
  const verifier = randomBytes(48).toString("base64url");
  const challenge = createHash("sha256")
    .update(verifier)
    .digest("base64url");
  return { verifier, challenge };
}

export function createState() {
  return randomBytes(24).toString("base64url");
}

export function cookieOptions(maxAgeSeconds: number) {
  return {
    httpOnly: true,
    sameSite: "lax" as const,
    secure: process.env.NODE_ENV === "production",
    path: "/",
    maxAge: maxAgeSeconds,
  };
}

export function decodeClaims(token: string): JwtClaims | null {
  const payload = token.split(".")[1];
  if (!payload) {
    return null;
  }
  try {
    const decoded = Buffer.from(payload, "base64url").toString("utf8");
    return JSON.parse(decoded) as JwtClaims;
  } catch {
    return null;
  }
}

function asString(value: unknown): string | null {
  return typeof value === "string" && value ? value : null;
}

function remainingSeconds(token: string, fallback: number): number {
  const claims = decodeClaims(token);
  const expiresAt = typeof claims?.exp === "number" ? claims.exp : 0;
  if (!expiresAt) {
    return fallback;
  }
  return Math.max(0, Math.floor(expiresAt - Date.now() / 1000));
}

export function sessionFromToken(token: string): Session | null {
  const claims = decodeClaims(token);
  if (!claims) {
    return null;
  }
  const subject = asString(claims.sub);
  const workspaceId = asString(claims.workspace_id);
  const expiresAt = typeof claims.exp === "number" ? claims.exp : 0;
  if (!subject || !workspaceId || expiresAt <= Date.now() / 1000) {
    return null;
  }
  const roles = Array.isArray(claims.roles)
    ? claims.roles.filter((role): role is string => typeof role === "string")
    : [];
  return {
    subject,
    name: asString(claims.name) ?? asString(claims.preferred_username),
    email: asString(claims.email),
    workspaceId,
    roles,
    expiresAt,
  };
}

export async function getSession(): Promise<Session | null> {
  const store = await cookies();
  const token = store.get(ACCESS_TOKEN_COOKIE)?.value;
  return token ? sessionFromToken(token) : null;
}

export async function getAccessToken(): Promise<string | null> {
  const store = await cookies();
  return store.get(ACCESS_TOKEN_COOKIE)?.value ?? null;
}

export function tokenMaxAge(token: string): number {
  return Math.max(0, Math.min(remainingSeconds(token, 300), 8 * 60 * 60));
}

export function refreshTokenMaxAge(token: string): number {
  return Math.max(
    0,
    Math.min(remainingSeconds(token, REFRESH_FALLBACK_MAX_AGE), REFRESH_FALLBACK_MAX_AGE),
  );
}

export async function refreshTokens(
  refreshToken: string,
): Promise<TokenSet | null> {
  const config = oidcConfig();
  const endpoints = oidcEndpoints();
  const form = new URLSearchParams({
    grant_type: "refresh_token",
    client_id: config.clientId,
    refresh_token: refreshToken,
  });

  let response: Response;
  try {
    response = await fetch(endpoints.token, {
      method: "POST",
      headers: { "content-type": "application/x-www-form-urlencoded" },
      body: form,
      cache: "no-store",
    });
  } catch {
    return null;
  }
  if (!response.ok) {
    return null;
  }
  const payload = (await response.json()) as TokenResponse;
  if (!payload.access_token) {
    return null;
  }
  return {
    accessToken: payload.access_token,
    refreshToken: payload.refresh_token ?? refreshToken,
    idToken: payload.id_token ?? null,
  };
}

export function applyTokens(response: NextResponse, tokens: TokenSet): void {
  const accessMaxAge = tokenMaxAge(tokens.accessToken);
  response.cookies.set(
    ACCESS_TOKEN_COOKIE,
    tokens.accessToken,
    cookieOptions(accessMaxAge),
  );
  if (tokens.idToken) {
    response.cookies.set(
      ID_TOKEN_COOKIE,
      tokens.idToken,
      cookieOptions(accessMaxAge),
    );
  }
  if (tokens.refreshToken) {
    response.cookies.set(
      REFRESH_TOKEN_COOKIE,
      tokens.refreshToken,
      cookieOptions(refreshTokenMaxAge(tokens.refreshToken)),
    );
  }
}

export function clearAuthCookies(response: NextResponse): void {
  response.cookies.delete(ACCESS_TOKEN_COOKIE);
  response.cookies.delete(ID_TOKEN_COOKIE);
  response.cookies.delete(REFRESH_TOKEN_COOKIE);
}
