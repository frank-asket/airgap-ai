import { NextRequest, NextResponse } from "next/server";

import { getAccessToken, oidcConfig } from "@/lib/auth";

const ALLOWED_PREFIXES = ["ready", "v1/documents"];

function isAllowed(path: string): boolean {
  return ALLOWED_PREFIXES.some(
    (prefix) => path === prefix || path.startsWith(`${prefix}/`),
  );
}

async function proxy(request: NextRequest, path: string[]) {
  if (path.some((segment) => segment === "." || segment === "..")) {
    return NextResponse.json({ detail: "Not found" }, { status: 404 });
  }
  const joined = path.join("/");
  if (!isAllowed(joined)) {
    return NextResponse.json({ detail: "Not found" }, { status: 404 });
  }

  const token = await getAccessToken();
  if (!token) {
    return NextResponse.json(
      { detail: "Sign in is required" },
      { status: 401 },
    );
  }

  const target = new URL(
    `${oidcConfig().apiUrl}/${joined}${request.nextUrl.search}`,
  );
  const headers = new Headers();
  headers.set("authorization", `Bearer ${token}`);
  const contentType = request.headers.get("content-type");
  if (contentType) {
    headers.set("content-type", contentType);
  }
  const accept = request.headers.get("accept");
  if (accept) {
    headers.set("accept", accept);
  }

  const hasBody = ["POST", "PUT", "PATCH"].includes(request.method);
  let response: Response;
  try {
    response = await fetch(target, {
      method: request.method,
      headers,
      body: hasBody ? await request.arrayBuffer() : undefined,
      cache: "no-store",
      redirect: "manual",
    });
  } catch {
    return NextResponse.json(
      { detail: "API is unreachable" },
      { status: 502 },
    );
  }

  const body = await response.arrayBuffer();
  const responseHeaders = {
    "content-type": response.headers.get("content-type") ?? "application/json",
  };
  if ([204, 205, 304].includes(response.status)) {
    return new NextResponse(null, {
      status: response.status,
      headers: responseHeaders,
    });
  }
  return new NextResponse(body, {
    status: response.status,
    headers: responseHeaders,
  });
}

type Context = { params: Promise<{ path: string[] }> };

export async function GET(request: NextRequest, context: Context) {
  return proxy(request, (await context.params).path);
}

export async function POST(request: NextRequest, context: Context) {
  return proxy(request, (await context.params).path);
}

export async function DELETE(request: NextRequest, context: Context) {
  return proxy(request, (await context.params).path);
}
