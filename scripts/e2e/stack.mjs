import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const BASE_URL = process.env.E2E_BASE_URL ?? "http://localhost:3000";
const KEYCLOAK_URL = process.env.E2E_KEYCLOAK_URL ?? "http://localhost:8081";
const KEYCLOAK_ADMIN = process.env.KEYCLOAK_ADMIN ?? "admin";
const KEYCLOAK_ADMIN_PASSWORD =
  process.env.KEYCLOAK_ADMIN_PASSWORD ?? "ci-e2e-keycloak-pass";
const USERNAME = process.env.E2E_USERNAME ?? "finance.user";
const PASSWORD = process.env.E2E_PASSWORD ?? "ci-e2e-user-pass";
const WORKSPACE_ID = process.env.E2E_WORKSPACE_ID ?? "finance-ci";
const FIXTURE = new URL("./finance_policy.pdf", import.meta.url);

class CookieJar {
  cookies = new Map();

  header() {
    return [...this.cookies]
      .map(([name, value]) => `${name}=${value}`)
      .join("; ");
  }

  store(response) {
    const headers = response.headers.getSetCookie?.() ?? [];
    for (const header of headers) {
      const pair = header.split(";")[0];
      const index = pair.indexOf("=");
      const name = pair.slice(0, index).trim();
      const value = pair.slice(index + 1).trim();
      if (!value || /max-age=0/i.test(header)) {
        this.cookies.delete(name);
      } else {
        this.cookies.set(name, value);
      }
    }
  }
}

async function send(jar, url, options = {}) {
  const headers = new Headers(options.headers ?? {});
  if (jar.header()) {
    headers.set("cookie", jar.header());
  }
  const response = await fetch(url, {
    ...options,
    headers,
    redirect: "manual",
  });
  jar.store(response);
  return response;
}

async function follow(jar, url, options = {}, maxRedirects = 10) {
  let method = options.method ?? "GET";
  let body = options.body;
  let response = await send(jar, url, { ...options, method, body });
  for (let step = 0; step < maxRedirects; step += 1) {
    if (![301, 302, 303, 307, 308].includes(response.status)) {
      return response;
    }
    const location = response.headers.get("location");
    if (!location) {
      return response;
    }
    url = new URL(location, url).toString();
    if ([301, 302, 303].includes(response.status) && method !== "GET") {
      method = "GET";
      body = undefined;
    }
    response = await send(jar, url, { ...options, method, body });
  }
  throw new Error("Too many redirects");
}

function decodeToken(token) {
  const payload = token.split(".")[1];
  const json = Buffer.from(payload, "base64url").toString("utf8");
  return JSON.parse(json);
}

function expiredCopy(token) {
  const [header, payload, signature] = token.split(".");
  const claims = decodeToken(token);
  claims.exp = claims.iat - 60;
  const encoded = Buffer.from(JSON.stringify(claims)).toString("base64url");
  return `${header}.${encoded}.${signature}`;
}

async function adminRequest(path, options = {}) {
  const tokenResponse = await fetch(
    `${KEYCLOAK_URL}/realms/master/protocol/openid-connect/token`,
    {
      method: "POST",
      headers: { "content-type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({
        client_id: "admin-cli",
        username: KEYCLOAK_ADMIN,
        password: KEYCLOAK_ADMIN_PASSWORD,
        grant_type: "password",
      }),
    },
  );
  assert.equal(tokenResponse.status, 200, "admin token request failed");
  const { access_token: token } = await tokenResponse.json();
  const response = await fetch(`${KEYCLOAK_URL}/admin/realms/airgap${path}`, {
    ...options,
    headers: {
      authorization: `Bearer ${token}`,
      "content-type": "application/json",
      ...(options.headers ?? {}),
    },
  });
  const text = await response.text();
  return { response, body: text ? JSON.parse(text) : null };
}

async function createUser() {
  const userPayload = {
    username: USERNAME,
    enabled: true,
    emailVerified: true,
    firstName: "Finance",
    lastName: "User",
    email: `${USERNAME}@example.com`,
    attributes: { workspace_id: [WORKSPACE_ID] },
    credentials: [{ type: "password", value: PASSWORD, temporary: false }],
  };
  const created = await adminRequest("/users", {
    method: "POST",
    body: JSON.stringify(userPayload),
  });
  assert.ok(
    [201, 409].includes(created.response.status),
    `user create failed with ${created.response.status}`,
  );
  const found = await adminRequest(
    `/users?username=${encodeURIComponent(USERNAME)}&exact=true`,
  );
  assert.equal(found.response.status, 200);
  assert.equal(found.body.length, 1, "test user was not created");
  const userId = found.body[0].id;
  const updated = await adminRequest(`/users/${userId}`, {
    method: "PUT",
    body: JSON.stringify({ ...userPayload, credentials: [] }),
  });
  assert.equal(updated.response.status, 204, "user attribute update failed");
  const password = await adminRequest(`/users/${userId}/reset-password`, {
    method: "PUT",
    body: JSON.stringify({
      type: "password",
      value: PASSWORD,
      temporary: false,
    }),
  });
  assert.equal(password.response.status, 204, "password reset failed");
  const roles = await adminRequest("/roles");
  const selected = roles.body
    .filter((role) => ["document_writer", "document_admin"].includes(role.name))
    .map((role) => ({ id: role.id, name: role.name }));
  assert.equal(selected.length, 2, "expected document roles were not found");
  const mapped = await adminRequest(`/users/${userId}/role-mappings/realm`, {
    method: "POST",
    body: JSON.stringify(selected),
  });
  assert.equal(mapped.response.status, 204, "role mapping failed");
  const user = await adminRequest(`/users/${userId}`);
  assert.deepEqual(user.body.attributes?.workspace_id, [WORKSPACE_ID]);
}

async function signIn() {
  const jar = new CookieJar();
  const login = await send(jar, `${BASE_URL}/api/auth/login`);
  assert.equal(login.status, 307, "login route did not redirect");
  const authUrl = login.headers.get("location");
  assert.ok(authUrl?.startsWith(KEYCLOAK_URL), "unexpected authorize URL");
  const page = await send(jar, authUrl);
  const html = await page.text();
  const action = html.match(/action="([^"]+)"/)?.[1]?.replaceAll("&amp;", "&");
  assert.ok(action, "Keycloak login form action not found");
  const response = await follow(jar, new URL(action, authUrl).toString(), {
    method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ username: USERNAME, password: PASSWORD }),
  });
  assert.equal(response.status, 200, "sign-in did not return the dashboard");
  const body = await response.text();
  assert.ok(body.includes("Document workspace"), "dashboard did not render");
  assert.ok(jar.cookies.get("airgap_access_token"), "access cookie missing");
  assert.ok(jar.cookies.get("airgap_refresh_token"), "refresh cookie missing");
  const claims = decodeToken(jar.cookies.get("airgap_access_token"));
  assert.ok(claims.sub, "subject claim missing");
  assert.equal(claims.workspace_id, WORKSPACE_ID, "workspace claim mismatch");
  assert.ok(claims.roles.includes("document_writer"), "writer role missing");
  assert.ok(
    Array.isArray(claims.aud)
      ? claims.aud.includes("airgap-api")
      : claims.aud === "airgap-api",
    "audience claim mismatch",
  );
  return jar;
}

async function checkRefresh(jar) {
  const before = jar.cookies.get("airgap_access_token");
  jar.cookies.set("airgap_access_token", expiredCopy(before));
  const response = await send(jar, `${BASE_URL}/`);
  assert.equal(response.status, 200, "page request after refresh failed");
  const body = await response.text();
  assert.ok(body.includes("Document workspace"), "dashboard did not render");
  const after = jar.cookies.get("airgap_access_token");
  assert.ok(after && after !== before, "access token was not refreshed");
  assert.ok(decodeToken(after).exp > Math.floor(Date.now() / 1000) + 60);
  const setCookies = response.headers.getSetCookie().join("\n");
  assert.match(setCookies, /airgap_refresh_token=/);
}

async function checkApiFlows(jar) {
  const ready = await send(jar, `${BASE_URL}/api/backend/ready`);
  assert.equal(ready.status, 200, "readiness through web proxy failed");

  const form = new FormData();
  form.append(
    "file",
    new Blob([readFileSync(FIXTURE)], { type: "application/pdf" }),
    "finance_policy.pdf",
  );
  const upload = await send(
    jar,
    `${BASE_URL}/api/backend/v1/documents?title=${encodeURIComponent("Expense and Reimbursement Policy")}`,
    { method: "POST", body: form },
  );
  assert.equal(upload.status, 201, `upload failed with ${upload.status}`);
  const document = await upload.json();
  assert.ok(document.id, "upload response had no id");
  assert.ok(document.chunks >= 1, "upload produced no chunks");

  const search = await send(
    jar,
    `${BASE_URL}/api/backend/v1/documents/search?q=${encodeURIComponent("expense approval")}`,
  );
  assert.equal(search.status, 200, `search failed with ${search.status}`);
  const searchBody = await search.json();
  assert.ok(
    searchBody.results.some((item) => item.document_id === document.id),
    "search did not return the uploaded document",
  );

  const answer = await send(
    jar,
    `${BASE_URL}/api/backend/v1/documents/answer`,
    {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        question: "How many days do employees have to submit an expense claim?",
      }),
    },
  );
  assert.equal(answer.status, 200, `answer failed with ${answer.status}`);
  const answerBody = await answer.json();
  assert.ok(answerBody.answer.includes("[S1]"), "answer has no citation");
  assert.ok(answerBody.sources.length >= 1, "answer has no sources");
  assert.equal(answerBody.sources[0].document_id, document.id);
  assert.equal(answerBody.sources[0].citation, "S1");
  return { document, searchCount: searchBody.results.length };
}

async function main() {
  const anonymous = await fetch(`${BASE_URL}/api/backend/ready`, {
    redirect: "manual",
  });
  assert.equal(anonymous.status, 401, "unauthenticated API call was allowed");

  await createUser();
  console.log("PASS user with workspace_id attribute and document roles");

  const jar = await signIn();
  console.log("PASS web sign-in and token claims");

  await checkRefresh(jar);
  console.log("PASS access token refresh");

  const result = await checkApiFlows(jar);
  console.log(
    `PASS upload, search (${result.searchCount} hits), and grounded answer with [S1] source`,
  );
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
