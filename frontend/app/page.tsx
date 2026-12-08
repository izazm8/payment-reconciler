import ReconcileView from "./components/ReconcileView";

// The home page (http://localhost:3001). It's a Server Component: it just lays out the page;
// the interactive part lives in ReconcileView ("use client").
export default function Home() {
  return (
    <main className="mx-auto w-full max-w-6xl px-6 py-10">
      <header className="mb-8">
        <h1 className="text-2xl font-semibold text-zinc-900">Payment Reconciliation</h1>
        <p className="mt-1 text-zinc-600">
          Rules match the easy payments, AI handles the messy ones, and anything uncertain goes to a person.
        </p>
      </header>
      <ReconcileView />
    </main>
  );
}
