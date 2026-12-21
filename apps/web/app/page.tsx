import { Dashboard } from "./dashboard";
import { Landing } from "./landing";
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
    return <Landing errorMessage={errorMessage} />;
  }

  return <Dashboard session={session} />;
}
