import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import Home from "@/app/page";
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

function makeToken(exp: number): string {
  const header = Buffer.from(JSON.stringify({ alg: "RS256" })).toString(
    "base64url",
  );
  const payload = Buffer.from(
    JSON.stringify({
      sub: "user-a",
      name: "Reader",
      workspace_id: "finance",
      roles: ["document_reader"],
      exp,
    }),
  ).toString("base64url");
  return `${header}.${payload}.signature`;
}

beforeEach(() => {
  cookieValues.clear();
});

describe("landing page", () => {
  it("shows the landing sections and sign-in link when signed out", async () => {
    const page = await Home({ searchParams: Promise.resolve({}) });
    const html = renderToStaticMarkup(page);

    expect(html).toContain("NYA Intelligence");
    expect(html).toContain("Answers from your private documents");
    expect(html).toContain('href="/api/auth/login"');
    expect(html).toContain("How it works");
    expect(html).toContain("Frequently asked questions");
    expect(html).toContain("Every answer cites its source");
  });

  it("shows a sign-in error message", async () => {
    const page = await Home({
      searchParams: Promise.resolve({ error: "signin_failed" }),
    });
    const html = renderToStaticMarkup(page);

    expect(html).toContain("Sign-in did not complete. Try again.");
  });

  it("shows the dashboard when a valid access token exists", async () => {
    cookieValues.set(
      ACCESS_TOKEN_COOKIE,
      makeToken(Math.floor(Date.now() / 1000) + 3600),
    );
    const page = await Home({ searchParams: Promise.resolve({}) });
    const html = renderToStaticMarkup(page);

    expect(html).toContain("Document workspace");
    expect(html).toContain("Reader");
    expect(html).toContain("finance");
    expect(html).toContain("Ask a question");
    expect(html).toContain("Upload a document");
  });
});
