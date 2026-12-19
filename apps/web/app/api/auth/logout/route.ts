import { NextRequest, NextResponse } from "next/server";

import {
  ID_TOKEN_COOKIE,
  STATE_COOKIE,
  VERIFIER_COOKIE,
  clearAuthCookies,
  oidcConfig,
  oidcEndpoints,
} from "@/lib/auth";

export async function GET(request: NextRequest) {
  const idToken = request.cookies.get(ID_TOKEN_COOKIE)?.value;
  const response = NextResponse.redirect(new URL("/", request.url));
  clearAuthCookies(response);
  response.cookies.delete(STATE_COOKIE);
  response.cookies.delete(VERIFIER_COOKIE);

  if (idToken) {
    const logoutUrl = new URL(oidcEndpoints().logout);
    logoutUrl.searchParams.set("client_id", oidcConfig().clientId);
    logoutUrl.searchParams.set("id_token_hint", idToken);
    logoutUrl.searchParams.set(
      "post_logout_redirect_uri",
      new URL("/", request.url).toString(),
    );
    return NextResponse.redirect(logoutUrl);
  }
  return response;
}
