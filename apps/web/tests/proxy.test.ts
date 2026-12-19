import { NextRequest } from "next/server";
import { afterEach, describe, expect, it, vi } from "vitest";

import {
  ACCESS_TOKEN_COOKIE,
  ID_TOKEN_COOKIE,
  REFRESH_TOKEN_COOKIE,
} from "@/lib/auth";
import { proxy } from "@/proxy";

function makeToken(exp: number): string {
  const header = Buffer.from(JSON.stringify({ alg: "RS256" })).toString(
    "base64url",
  );
  const payload = Buffer.from(
    JSON.stringify({ sub: "user-a", workspace_id: "finance", exp }),
  ).toString("base64url");
  return `${header}.${payload}.signature`;
}

const now = Math.floor(Date.now() / 1000);
const validAccess = makeToken(now + 3600);
const expiredAccess = makeToken(now - 60);
const refreshedAccess = makeToken(now + 7200);

function tokenResponse(body: Record<string, string>): Response {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: { "content-type": "application/json" },
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("refresh proxy", () => {
  it("lets a valid access token pass through without refreshing", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const request = new NextRequest("http://localhost:3000/api/backend/ready", {
      headers: { cookie: `${ACCESS_TOKEN_COOKIE}=${validAccess}` },
    });

    const response = await proxy(request);

    expect(response.status).toBe(200);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("refreshes an expired access token and sends the new token downstream", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      tokenResponse({
        access_token: refreshedAccess,
        refresh_token: "rotated-refresh",
        id_token: "new-id-token",
      }),
    );
    vi.stubGlobal("fetch", fetchMock);
    const request = new NextRequest("http://localhost:3000/api/backend/ready", {
      headers: {
        cookie: `${ACCESS_TOKEN_COOKIE}=${expiredAccess}; ${REFRESH_TOKEN_COOKIE}=old-refresh`,
      },
    });

    const response = await proxy(request);

    expect(response.status).toBe(200);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toContain("/protocol/openid-connect/token");
    const form = new URLSearchParams(String(init.body));
    expect(form.get("grant_type")).toBe("refresh_token");
    expect(form.get("refresh_token")).toBe("old-refresh");
    expect(response.cookies.get(ACCESS_TOKEN_COOKIE)?.value).toBe(
      refreshedAccess,
    );
    expect(response.cookies.get(REFRESH_TOKEN_COOKIE)?.value).toBe(
      "rotated-refresh",
    );
    expect(response.cookies.get(ID_TOKEN_COOKIE)?.value).toBe("new-id-token");
    const downstreamCookie =
      response.headers.get("x-middleware-request-cookie") ?? "";
    expect(downstreamCookie).toContain(
      `${ACCESS_TOKEN_COOKIE}=${refreshedAccess}`,
    );
  });

  it("returns 401 for API calls when no tokens exist", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const request = new NextRequest("http://localhost:3000/api/backend/ready");

    const response = await proxy(request);

    expect(response.status).toBe(401);
    expect(await response.json()).toEqual({ detail: "Sign in is required" });
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("renders the page when no tokens exist on a page request", async () => {
    const request = new NextRequest("http://localhost:3000/");
    const response = await proxy(request);
    expect(response.status).toBe(200);
    expect(response.cookies.get(ACCESS_TOKEN_COOKIE)?.value).toBeFalsy();
  });

  it("clears cookies and returns 401 for API calls when refresh fails", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response("invalid_grant", { status: 400 })),
    );
    const request = new NextRequest("http://localhost:3000/api/backend/ready", {
      headers: {
        cookie: `${ACCESS_TOKEN_COOKIE}=${expiredAccess}; ${REFRESH_TOKEN_COOKIE}=bad-refresh`,
      },
    });

    const response = await proxy(request);

    expect(response.status).toBe(401);
    expect(await response.json()).toEqual({
      detail: "Session expired. Sign in again.",
    });
    expect(response.cookies.get(ACCESS_TOKEN_COOKIE)?.value).toBeFalsy();
    expect(response.cookies.get(REFRESH_TOKEN_COOKIE)?.value).toBeFalsy();
  });

  it("clears cookies and renders the page when refresh fails on a page request", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response("invalid_grant", { status: 400 })),
    );
    const request = new NextRequest("http://localhost:3000/", {
      headers: { cookie: `${REFRESH_TOKEN_COOKIE}=bad-refresh` },
    });

    const response = await proxy(request);

    expect(response.status).toBe(200);
    expect(response.cookies.get(ACCESS_TOKEN_COOKIE)?.value).toBeFalsy();
    expect(response.cookies.get(REFRESH_TOKEN_COOKIE)?.value).toBeFalsy();
  });

  it("does not intercept auth routes", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const request = new NextRequest("http://localhost:3000/api/auth/login");
    const response = await proxy(request);
    expect(response.status).toBe(200);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("lets the session route answer when no tokens exist", async () => {
    const request = new NextRequest("http://localhost:3000/api/session");
    const response = await proxy(request);
    expect(response.status).toBe(200);
  });
});
