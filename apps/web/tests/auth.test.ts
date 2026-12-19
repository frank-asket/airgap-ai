import { createHash } from "node:crypto";

import { NextRequest } from "next/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { GET as callback } from "@/app/api/auth/callback/route";
import { GET as login } from "@/app/api/auth/login/route";
import { GET as logout } from "@/app/api/auth/logout/route";
import {
  ACCESS_TOKEN_COOKIE,
  ID_TOKEN_COOKIE,
  REFRESH_TOKEN_COOKIE,
  STATE_COOKIE,
  VERIFIER_COOKIE,
  refreshTokens,
  sessionFromToken,
  tokenMaxAge,
} from "@/lib/auth";

function makeToken(claims: Record<string, unknown>): string {
  const header = Buffer.from(JSON.stringify({ alg: "RS256" })).toString(
    "base64url",
  );
  const payload = Buffer.from(JSON.stringify(claims)).toString("base64url");
  return `${header}.${payload}.signature`;
}

const futureExp = Math.floor(Date.now() / 1000) + 3600;
const accessToken = makeToken({
  sub: "user-a",
  name: "Reader",
  workspace_id: "finance",
  roles: ["document_reader"],
  exp: futureExp,
});

describe("auth helpers", () => {
  it("reads the session from a valid access token", () => {
    const session = sessionFromToken(accessToken);
    expect(session).toMatchObject({
      subject: "user-a",
      name: "Reader",
      workspaceId: "finance",
      roles: ["document_reader"],
    });
  });

  it("rejects an expired token", () => {
    const expired = makeToken({
      sub: "user-a",
      workspace_id: "finance",
      exp: Math.floor(Date.now() / 1000) - 10,
    });
    expect(sessionFromToken(expired)).toBeNull();
  });

  it("caps cookie max age at eight hours", () => {
    const longLived = makeToken({ exp: futureExp + 86_400 });
    expect(tokenMaxAge(longLived)).toBe(8 * 60 * 60);
  });

  it("refreshes tokens through the token endpoint", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          access_token: "new-access",
          refresh_token: "new-refresh",
          id_token: "new-id",
        }),
        { status: 200, headers: { "content-type": "application/json" } },
      ),
    );
    vi.stubGlobal("fetch", fetchMock);

    const tokens = await refreshTokens("old-refresh");

    expect(tokens).toEqual({
      accessToken: "new-access",
      refreshToken: "new-refresh",
      idToken: "new-id",
    });
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe(
      "http://localhost:8080/realms/airgap/protocol/openid-connect/token",
    );
    expect(init.method).toBe("POST");
    const form = new URLSearchParams(String(init.body));
    expect(form.get("grant_type")).toBe("refresh_token");
    expect(form.get("refresh_token")).toBe("old-refresh");
    expect(form.get("client_id")).toBe("airgap-api");
  });

  it("keeps the old refresh token when the response omits a new one", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ access_token: "new-access" }), {
          status: 200,
        }),
      ),
    );

    const tokens = await refreshTokens("old-refresh");

    expect(tokens?.refreshToken).toBe("old-refresh");
  });

  it("returns null when refresh fails", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response("invalid_grant", { status: 400 })),
    );
    expect(await refreshTokens("bad-refresh")).toBeNull();
  });

  it("returns null when the token endpoint is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
    expect(await refreshTokens("refresh")).toBeNull();
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("login route", () => {
  it("redirects to Keycloak with PKCE and state cookies", async () => {
    const response = await login(
      new NextRequest("http://localhost:3000/api/auth/login"),
    );

    expect(response.status).toBe(307);
    const location = new URL(response.headers.get("location") ?? "");
    expect(location.origin).toBe("http://localhost:8080");
    expect(location.pathname).toBe(
      "/realms/airgap/protocol/openid-connect/auth",
    );
    expect(location.searchParams.get("client_id")).toBe("airgap-api");
    expect(location.searchParams.get("response_type")).toBe("code");
    expect(location.searchParams.get("redirect_uri")).toBe(
      "http://localhost:3000/api/auth/callback",
    );
    expect(location.searchParams.get("code_challenge_method")).toBe("S256");

    const state = response.cookies.get(STATE_COOKIE)?.value;
    const verifier = response.cookies.get(VERIFIER_COOKIE)?.value;
    expect(state).toBeTruthy();
    expect(verifier).toBeTruthy();
    expect(location.searchParams.get("state")).toBe(state);
    const expectedChallenge = createHash("sha256")
      .update(verifier ?? "")
      .digest("base64url");
    expect(location.searchParams.get("code_challenge")).toBe(expectedChallenge);
  });
});

describe("callback route", () => {
  beforeEach(() => {
    vi.unstubAllGlobals();
  });

  it("exchanges the code and stores access, ID, and refresh tokens", async () => {
    const state = "state-123";
    const verifier = "verifier-123";
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          access_token: accessToken,
          refresh_token: "refresh-token-123",
          id_token: makeToken({ sub: "user-a", exp: futureExp }),
        }),
        { status: 200, headers: { "content-type": "application/json" } },
      ),
    );
    vi.stubGlobal("fetch", fetchMock);
    const request = new NextRequest(
      `http://localhost:3000/api/auth/callback?code=code-123&state=${state}`,
      {
        headers: {
          cookie: `${STATE_COOKIE}=${state}; ${VERIFIER_COOKIE}=${verifier}`,
        },
      },
    );

    const response = await callback(request);

    expect(response.status).toBe(307);
    expect(response.headers.get("location")).toBe("http://localhost:3000/");
    expect(response.cookies.get(ACCESS_TOKEN_COOKIE)?.value).toBe(accessToken);
    expect(response.cookies.get(REFRESH_TOKEN_COOKIE)?.value).toBe(
      "refresh-token-123",
    );
    expect(response.cookies.get(ID_TOKEN_COOKIE)?.value).toBeTruthy();
    expect(response.cookies.get(STATE_COOKIE)?.value).toBeFalsy();
    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    const form = new URLSearchParams(String(init.body));
    expect(form.get("grant_type")).toBe("authorization_code");
    expect(form.get("code")).toBe("code-123");
    expect(form.get("code_verifier")).toBe(verifier);
  });

  it("rejects a callback with a wrong state", async () => {
    const request = new NextRequest(
      "http://localhost:3000/api/auth/callback?code=code&state=wrong",
      {
        headers: { cookie: `${STATE_COOKIE}=expected; ${VERIFIER_COOKIE}=v` },
      },
    );
    const response = await callback(request);
    expect(response.headers.get("location")).toBe(
      "http://localhost:3000/?error=signin_failed",
    );
  });

  it("redirects with an error when Keycloak returns an error", async () => {
    const request = new NextRequest(
      "http://localhost:3000/api/auth/callback?error=access_denied",
    );
    const response = await callback(request);
    expect(response.headers.get("location")).toBe(
      "http://localhost:3000/?error=signin_failed",
    );
  });

  it("redirects with an error when the token exchange fails", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response("invalid_grant", { status: 400 })),
    );
    const request = new NextRequest(
      "http://localhost:3000/api/auth/callback?code=code&state=state-1",
      {
        headers: {
          cookie: `${STATE_COOKIE}=state-1; ${VERIFIER_COOKIE}=verifier`,
        },
      },
    );
    const response = await callback(request);
    expect(response.headers.get("location")).toBe(
      "http://localhost:3000/?error=signin_failed",
    );
  });
});

describe("logout route", () => {
  it("clears cookies and ends the Keycloak session when an ID token exists", async () => {
    const request = new NextRequest("http://localhost:3000/api/auth/logout", {
      headers: { cookie: `${ID_TOKEN_COOKIE}=id-token-123` },
    });

    const response = await logout(request);

    expect(response.status).toBe(307);
    const location = new URL(response.headers.get("location") ?? "");
    expect(location.pathname).toBe("/realms/airgap/protocol/openid-connect/logout");
    expect(location.searchParams.get("id_token_hint")).toBe("id-token-123");
    expect(response.cookies.get(ACCESS_TOKEN_COOKIE)?.value).toBeFalsy();
    expect(response.cookies.get(ID_TOKEN_COOKIE)?.value).toBeFalsy();
    expect(response.cookies.get(REFRESH_TOKEN_COOKIE)?.value).toBeFalsy();
  });

  it("clears cookies and redirects home without an ID token", async () => {
    const request = new NextRequest("http://localhost:3000/api/auth/logout");
    const response = await logout(request);

    expect(response.headers.get("location")).toBe("http://localhost:3000/");
    expect(response.cookies.get(ACCESS_TOKEN_COOKIE)?.value).toBeFalsy();
    expect(response.cookies.get(REFRESH_TOKEN_COOKIE)?.value).toBeFalsy();
  });
});
