"use client";

import { createAuthClient } from "@neon/auth/next";
import { createRealtimeClient, type SealedLiveQuery } from "@neon/realtime/client";
import { RealtimeProvider, useLiveQuery } from "@neon/realtime-react";
import Link from "next/link";
import { type FormEvent, useEffect, useState } from "react";

const auth = createAuthClient();
type WarehouseRow = { id: number; total: number };
type Activity = { total: number; query: SealedLiveQuery<WarehouseRow>; url: string };

async function fetchActivity(signal?: AbortSignal): Promise<Activity> {
  const response = await fetch("/api/warehouse", { signal, cache: "no-store" });
  if (!response.ok) throw new Error("Warehouse activity is unavailable.");
  return response.json();
}

async function renewActivity() {
  return (await fetchActivity()).query;
}

function LiveCount({ activity }: { activity: Activity }) {
  const { data, status } = useLiveQuery(activity.query, { refreshQuery: renewActivity });
  return (
    <p>
      {(data?.[0]?.total ?? activity.total).toLocaleString()} jobs stored
      {status === "error" && " · Live updates unavailable"}
    </p>
  );
}

function LiveWarehouse({ activity }: { activity: Activity }) {
  const [client] = useState(() => createRealtimeClient({ url: activity.url }));
  return (
    <RealtimeProvider client={client}>
      <LiveCount activity={activity} />
    </RealtimeProvider>
  );
}

function WarehouseActivity() {
  const [activity, setActivity] = useState<Activity>();
  const [error, setError] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    fetchActivity(controller.signal).then(setActivity).catch(() => {
      if (!controller.signal.aborted) setError(true);
    });
    return () => controller.abort();
  }, []);
  if (error) return <p role="status">Warehouse activity is unavailable.</p>;
  return activity ? <LiveWarehouse activity={activity} /> : <p>Loading warehouse activity…</p>;
}

export default function AccountPage() {
  const { data, isPending } = auth.useSession();
  const [register, setRegister] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const email = String(fields.get("email"));
    const password = String(fields.get("password"));
    setMessage("");
    setBusy(true);
    try {
      const result = register
        ? await auth.signUp.email({ name: String(fields.get("name")), email, password })
        : await auth.signIn.email({ email, password });
      if (result.error) setMessage(result.error.message ?? "Unable to continue.");
      else if (result.data?.token) window.location.reload();
      else setMessage("Check your email to finish signing up.");
    } catch {
      setMessage("Account service unavailable.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="account-page">
      <Link href="/">Back to CareerLens</Link>
      <h1>CareerLens account</h1>
      {isPending ? <p>Checking session…</p> : data?.user ? (
        <>
          <p>Signed in as {data.user.email}</p>
          <WarehouseActivity />
          <button type="button" className="primary" onClick={async () => {
            const result = await auth.signOut();
            if (result.error) setMessage("Unable to sign out.");
            else window.location.reload();
          }}>Sign out</button>
        </>
      ) : (
        <form onSubmit={submit}>
          {register && <label>Name<input name="name" autoComplete="name" required /></label>}
          <label>Email<input name="email" type="email" autoComplete="email" required /></label>
          <label>Password<input name="password" type="password" autoComplete={register ? "new-password" : "current-password"} minLength={8} required /></label>
          <button type="submit" className="primary" disabled={busy}>{register ? "Create account" : "Sign in"}</button>
          <button type="button" onClick={() => { setRegister(!register); setMessage(""); }}>
            {register ? "Use an existing account" : "Create an account"}
          </button>
        </form>
      )}
      {message && <p role="status">{message}</p>}
    </main>
  );
}
