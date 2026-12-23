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

const WRITER = {
  username: USERNAME,
  password: PASSWORD,
  workspaceId: WORKSPACE_ID,
  roles: ["document_writer", "document_admin"],
  firstName: "Finance",
  lastName: "User",
};
const READER = {
  username: "finance.reader",
  password: "ci-e2e-reader-pass",
  workspaceId: WORKSPACE_ID,
  roles: ["document_reader"],
  firstName: "Finance",
  lastName: "Reader",
};
const UNGRANTED = {
  username: "finance.ungranted",
  password: "ci-e2e-ungranted-pass",
  workspaceId: WORKSPACE_ID,
  roles: ["document_reader"],
  firstName: "Finance",
  lastName: "Ungranted",
};
const CROSS_WORKSPACE = {
  username: "healthcare.user",
  password: "ci-e2e-other-pass",
  workspaceId: "healthcare-ci",
  roles: ["document_reader"],
  firstName: "Healthcare",
  lastName: "User",
};
const ALL_USERS = [WRITER, READER, UNGRANTED, CROSS_WORKSPACE];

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

async function createUser(user) {
  const userPayload = {
    username: user.username,
    enabled: true,
    emailVerified: true,
    firstName: user.firstName,
    lastName: user.lastName,
    email: `${user.username}@example.com`,
    attributes: { workspace_id: [user.workspaceId] },
    credentials: [
      { type: "password", value: user.password, temporary: false },
    ],
  };
  const created = await adminRequest("/users", {
    method: "POST",
    body: JSON.stringify(userPayload),
  });
  assert.ok(
    [201, 409].includes(created.response.status),
    `user ${user.username} create failed with ${created.response.status}`,
  );
  const found = await adminRequest(
    `/users?username=${encodeURIComponent(user.username)}&exact=true`,
  );
  assert.equal(found.response.status, 200);
  assert.equal(found.body.length, 1, `test user ${user.username} not found`);
  const userId = found.body[0].id;
  const updated = await adminRequest(`/users/${userId}`, {
    method: "PUT",
    body: JSON.stringify({ ...userPayload, credentials: [] }),
  });
  assert.equal(
    updated.response.status,
    204,
    `user ${user.username} attribute update failed`,
  );
  const password = await adminRequest(`/users/${userId}/reset-password`, {
    method: "PUT",
    body: JSON.stringify({
      type: "password",
      value: user.password,
      temporary: false,
    }),
  });
  assert.equal(
    password.response.status,
    204,
    `user ${user.username} password reset failed`,
  );
  const roles = await adminRequest("/roles");
  const selected = roles.body
    .filter((role) => user.roles.includes(role.name))
    .map((role) => ({ id: role.id, name: role.name }));
  assert.equal(
    selected.length,
    user.roles.length,
    `expected roles for ${user.username} were not found`,
  );
  const mapped = await adminRequest(`/users/${userId}/role-mappings/realm`, {
    method: "POST",
    body: JSON.stringify(selected),
  });
  assert.equal(
    mapped.response.status,
    204,
    `user ${user.username} role mapping failed`,
  );
  const stored = await adminRequest(`/users/${userId}`);
  assert.deepEqual(stored.body.attributes?.workspace_id, [user.workspaceId]);
}

async function signIn(user) {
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
    body: new URLSearchParams({
      username: user.username,
      password: user.password,
    }),
  });
  assert.equal(
    response.status,
    200,
    `sign-in for ${user.username} did not return the dashboard`,
  );
  const body = await response.text();
  assert.ok(body.includes("Document workspace"), "dashboard did not render");
  assert.ok(jar.cookies.get("airgap_access_token"), "access cookie missing");
  assert.ok(jar.cookies.get("airgap_refresh_token"), "refresh cookie missing");
  const claims = decodeToken(jar.cookies.get("airgap_access_token"));
  assert.ok(claims.sub, "subject claim missing");
  assert.equal(
    claims.workspace_id,
    user.workspaceId,
    "workspace claim mismatch",
  );
  for (const role of user.roles) {
    assert.ok(claims.roles.includes(role), `${role} role missing`);
  }
  assert.ok(
    Array.isArray(claims.aud)
      ? claims.aud.includes("airgap-api")
      : claims.aud === "airgap-api",
    "audience claim mismatch",
  );
  return { jar, subject: claims.sub, claims };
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

async function uploadDocument(jar, title) {
  const form = new FormData();
  form.append(
    "file",
    new Blob([readFileSync(FIXTURE)], { type: "application/pdf" }),
    "finance_policy.pdf",
  );
  return send(
    jar,
    `${BASE_URL}/api/backend/v1/documents?title=${encodeURIComponent(title)}`,
    { method: "POST", body: form },
  );
}

async function searchDocuments(jar, query) {
  const search = await send(
    jar,
    `${BASE_URL}/api/backend/v1/documents/search?q=${encodeURIComponent(query)}`,
  );
  assert.equal(search.status, 200, `search failed with ${search.status}`);
  return (await search.json()).results;
}

async function answerQuestion(jar, question) {
  const answer = await send(jar, `${BASE_URL}/api/backend/v1/documents/answer`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ question }),
  });
  assert.equal(answer.status, 200, `answer failed with ${answer.status}`);
  return answer.json();
}

async function checkApiFlows(jar) {
  const ready = await send(jar, `${BASE_URL}/api/backend/ready`);
  assert.equal(ready.status, 200, "readiness through web proxy failed");

  const upload = await uploadDocument(jar, "Expense and Reimbursement Policy");
  assert.equal(upload.status, 201, `upload failed with ${upload.status}`);
  const document = await upload.json();
  assert.ok(document.id, "upload response had no id");
  assert.ok(document.chunks >= 1, "upload produced no chunks");

  const results = await searchDocuments(jar, "expense approval");
  assert.ok(
    results.some((item) => item.document_id === document.id),
    "search did not return the uploaded document",
  );

  const answerBody = await answerQuestion(
    jar,
    "How many days do employees have to submit an expense claim?",
  );
  assert.ok(answerBody.answer.includes("[S1]"), "answer has no citation");
  assert.ok(answerBody.sources.length >= 1, "answer has no sources");
  assert.equal(answerBody.sources[0].document_id, document.id);
  assert.equal(answerBody.sources[0].citation, "S1");
  return { document, searchCount: results.length };
}

async function checkAccessControl(writerJar, writerResult) {
  const { document } = writerResult;
  const reader = await signIn(READER);
  const ungranted = await signIn(UNGRANTED);
  const crossWorkspace = await signIn(CROSS_WORKSPACE);
  console.log(
    "PASS reader, ungranted, and cross-workspace users sign in with expected claims",
  );

  const question = "How many days do employees have to submit an expense claim?";

  // A reader cannot upload until a writer or admin grants access.
  const readerUpload = await uploadDocument(reader.jar, "Reader Upload");
  assert.equal(
    readerUpload.status,
    403,
    `reader upload was not denied (${readerUpload.status})`,
  );
  console.log("PASS reader upload denied with 403");

  const grant = await send(
    writerJar,
    `${BASE_URL}/api/backend/v1/documents/${document.id}/acl`,
    {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ subject: reader.subject, permission: "read" }),
    },
  );
  assert.equal(
    grant.status,
    204,
    `ACL grant failed with ${grant.status}`,
  );

  const readerResults = await searchDocuments(reader.jar, "expense approval");
  assert.ok(
    readerResults.some((item) => item.document_id === document.id),
    "granted reader did not find the shared document",
  );
  const readerAnswer = await answerQuestion(reader.jar, question);
  assert.ok(readerAnswer.answer.includes("[S1]"), "reader answer has no citation");
  assert.ok(
    readerAnswer.sources.some((source) => source.document_id === document.id),
    "reader answer did not cite the shared document",
  );
  console.log("PASS reader with ACL grant gets search hit and cited answer");

  const ungrantedResults = await searchDocuments(
    ungranted.jar,
    "expense approval",
  );
  assert.equal(
    ungrantedResults.length,
    0,
    `ungranted user got ${ungrantedResults.length} search results`,
  );
  const ungrantedAnswer = await answerQuestion(ungranted.jar, question);
  assert.equal(
    ungrantedAnswer.sources.length,
    0,
    "ungranted answer cited a source",
  );
  assert.match(
    ungrantedAnswer.answer,
    /do not have enough information/i,
    "ungranted answer did not abstain",
  );
  console.log(
    "PASS ungranted same-workspace reader gets empty search and abstained answer",
  );

  const crossResults = await searchDocuments(
    crossWorkspace.jar,
    "expense approval",
  );
  assert.equal(
    crossResults.length,
    0,
    `cross-workspace user got ${crossResults.length} search results`,
  );
  const crossAnswer = await answerQuestion(crossWorkspace.jar, question);
  assert.equal(
    crossAnswer.sources.length,
    0,
    "cross-workspace answer cited a source",
  );
  assert.match(
    crossAnswer.answer,
    /do not have enough information/i,
    "cross-workspace answer did not abstain",
  );
  const crossUpload = await uploadDocument(
    crossWorkspace.jar,
    "Cross Workspace Upload",
  );
  assert.equal(
    crossUpload.status,
    403,
    `cross-workspace reader upload was not denied (${crossUpload.status})`,
  );
  console.log(
    "PASS cross-workspace reader gets empty search, abstained answer, and upload denied",
  );
}

async function main() {
  const anonymous = await fetch(`${BASE_URL}/api/backend/ready`, {
    redirect: "manual",
  });
  assert.equal(anonymous.status, 401, "unauthenticated API call was allowed");

  for (const user of ALL_USERS) {
    await createUser(user);
  }
  console.log(
    "PASS users with workspace_id attributes and document roles",
  );

  const writer = await signIn(WRITER);
  console.log("PASS web sign-in and token claims");

  await checkRefresh(writer.jar);
  console.log("PASS access token refresh");

  const result = await checkApiFlows(writer.jar);
  console.log(
    `PASS upload, search (${result.searchCount} hits), and grounded answer with [S1] source`,
  );

  await checkAccessControl(writer.jar, result);
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
