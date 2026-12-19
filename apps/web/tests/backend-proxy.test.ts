import { NextRequest } from "next/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { DELETE, GET, POST } from "@/app/api/backend/[...path]/route";
import { ACCESS_TOKEN_COOKIE } from "@/lib/auth";

const { cookieValues } = vi.hoisted(() => ({
  cookieValues: new Map<string, string>(),
}));

vi.mock("next/headers", () => ({
  cookies: async () => ({
    get: (name: string) => {
      const value = cookieValues.get(name);
      return value ? { name, value } : undefined;
    },
  }),
}));

const context = (path: string[]) => ({
  params: Promise.resolve({ path }),
});

beforeEach(() => {
  cookieValues.clear();
  cookieValues.set(ACCESS_TOKEN_COOKIE, "access-token-123");
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("API proxy route", () => {
  it("forwards GET requests with auth, query, and response status", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ results: [{ title: "Policy" }] }), {
        status: 200,
        headers: { "content-type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);
    const request = new NextRequest(
      "http://localhost:3000/api/backend/v1/documents/search?q=policy&limit=5",
    );

    const response = await GET(request, context(["v1", "documents", "search"]));

    expect(response.status).toBe(200);
    expect(await response.json()).toEqual({
      results: [{ title: "Policy" }],
    });
    const [url, init] = fetchMock.mock.calls[0] as [URL, RequestInit];
    expect(url.toString()).toBe(
      "http://localhost:8000/v1/documents/search?q=policy&limit=5",
    );
    expect(init.method).toBe("GET");
    expect(new Headers(init.headers).get("authorization")).toBe(
      "Bearer access-token-123",
    );
  });

  it("forwards POST bodies and content type", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ answer: "Grounded", sources: [] }), {
        status: 200,
        headers: { "content-type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);
    const request = new NextRequest(
      "http://localhost:3000/api/backend/v1/documents/answer",
      {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ question: "What is the policy?" }),
      },
    );

    const response = await POST(request, context(["v1", "documents", "answer"]));

    expect(response.status).toBe(200);
    const [url, init] = fetchMock.mock.calls[0] as [URL, RequestInit];
    expect(url.toString()).toBe("http://localhost:8000/v1/documents/answer");
    expect(init.method).toBe("POST");
    expect(new Headers(init.headers).get("content-type")).toBe(
      "application/json",
    );
    const sentBody = Buffer.from(init.body as ArrayBuffer).toString("utf8");
    expect(sentBody).toContain("What is the policy?");
  });

  it("forwards DELETE requests", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);
    const request = new NextRequest(
      "http://localhost:3000/api/backend/v1/documents/doc-1",
      { method: "DELETE" },
    );

    const response = await DELETE(request, context(["v1", "documents", "doc-1"]));

    expect(response.status).toBe(204);
    const [url, init] = fetchMock.mock.calls[0] as [URL, RequestInit];
    expect(url.toString()).toBe("http://localhost:8000/v1/documents/doc-1");
    expect(init.method).toBe("DELETE");
    expect(init.body).toBeUndefined();
  });

  it("returns 401 without an access token", async () => {
    cookieValues.clear();
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const request = new NextRequest("http://localhost:3000/api/backend/ready");

    const response = await GET(request, context(["ready"]));

    expect(response.status).toBe(401);
    expect(await response.json()).toEqual({ detail: "Sign in is required" });
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("blocks paths outside the allowlist", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const request = new NextRequest("http://localhost:3000/api/backend/v1/chat");

    const response = await GET(request, context(["v1", "chat"]));

    expect(response.status).toBe(404);
    expect(await response.json()).toEqual({ detail: "Not found" });
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("blocks dot segments inside an allowed prefix", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const request = new NextRequest(
      "http://localhost:3000/api/backend/v1/documents/../chat",
    );

    const response = await GET(
      request,
      context(["v1", "documents", "..", "chat"]),
    );

    expect(response.status).toBe(404);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("returns 502 when the API is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
    const request = new NextRequest("http://localhost:3000/api/backend/ready");

    const response = await GET(request, context(["ready"]));

    expect(response.status).toBe(502);
    expect(await response.json()).toEqual({ detail: "API is unreachable" });
  });

  it("passes through upstream error details", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ detail: "Local embedding failed" }), {
          status: 503,
          headers: { "content-type": "application/json" },
        }),
      ),
    );
    const request = new NextRequest("http://localhost:3000/api/backend/ready");

    const response = await GET(request, context(["ready"]));

    expect(response.status).toBe(503);
    expect(await response.json()).toEqual({ detail: "Local embedding failed" });
  });
});
