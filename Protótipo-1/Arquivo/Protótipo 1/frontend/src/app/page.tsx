import { Suspense } from "react";

import { StatusPanel, SystemStatus } from "../components/system-status";

export default function Home() {
  return (
    <div className="shell mx-auto flex min-h-dvh w-full max-w-6xl flex-col px-6 sm:px-10">
      <header className="flex items-center gap-3 border-b border-white/10 py-7">
        <span className="brand-mark" aria-hidden="true" />
        <span className="text-xs font-semibold tracking-[0.25em]">
          BALDO TECHNOLOGIES
        </span>
      </header>
      <main className="grid flex-1 content-center items-end gap-12 py-20 md:grid-cols-[1fr_19rem] md:py-28">
        <div>
          <p className="mb-6 text-xs font-semibold tracking-[0.22em] text-mint uppercase">
            Nexora Discovery V0.1
          </p>
          <h1 className="hero-title">NEXORA <span>AI</span></h1>
          <p className="mt-7 text-lg text-muted sm:text-2xl" lang="en">
            Intelligence that drives profit.
          </p>
        </div>
        <Suspense fallback={<StatusPanel state="loading" />}>
          <SystemStatus />
        </Suspense>
      </main>
      <footer className="border-t border-white/10 py-6 text-xs text-muted" lang="en">
        Building the future through intelligence.
      </footer>
    </div>
  );
}
