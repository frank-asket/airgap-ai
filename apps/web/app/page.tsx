import { Dashboard } from "./dashboard";
import { getSession } from "@/lib/auth";

const errorMessages: Record<string, string> = {
  signin_failed: "Sign-in did not complete. Try again.",
};

export default async function Home({
  searchParams,
}: {
  searchParams: Promise<{ error?: string }>;
}) {
  const { error } = await searchParams;
  const session = await getSession();
  const errorMessage = error ? (errorMessages[error] ?? "Sign-in failed.") : null;

  if (!session) {
    return (
      <main className="centered">
        <section className="signin-card">
          <div className="brand">
            <span className="brand-mark" aria-hidden="true">
              N
            </span>
            <span className="brand-name">NYA Intelligence</span>
          </div>
          <div className="signin-copy">
            <p className="eyebrow">Private document workspace</p>
            <h1>Sign in to continue</h1>
            <p className="muted prose">
              Search approved documents and get grounded answers with sources.
              Your account controls which documents you can see.
            </p>
          </div>
          {errorMessage ? (
            <p className="alert" role="alert">
              {errorMessage}
            </p>
          ) : null}
          <a className="button primary full" href="/api/auth/login">
            Sign in with your organization account
          </a>
          <p className="signin-note">
            Local sign-in through Keycloak. Tokens stay in secure server
            cookies.
          </p>
        </section>
      </main>
    );
  }

  return <Dashboard session={session} />;
}
