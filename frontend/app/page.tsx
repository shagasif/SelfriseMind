"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useAuth } from "@/hooks/useAuth";
import { fetchBackendHealth } from "@/services/api";
import type { HealthResponse } from "@/types/api";

export default function HomePage() {
  const { user, loading: authLoading } = useAuth();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetchBackendHealth()
      .then((data) => {
        if (!active) return;
        setHealth(data);
        setHealthError(null);
      })
      .catch((err) => {
        if (!active) return;
        setHealth(null);
        setHealthError(err instanceof Error ? err.message : "Backend unavailable");
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <main className="min-h-screen bg-[#D8C8C0] text-[#2A1B24] flex items-center justify-center p-6">
      <section className="w-full max-w-2xl rounded-2xl bg-white p-8 md:p-10 shadow-md border border-[#633D55]/15">
        <span className="inline-flex items-center rounded-full bg-[#899B86]/20 px-3 py-1 text-xs font-semibold text-[#3F5D3C]">
          SelfriseMind · Personalized Learning Platform
        </span>

        <h1 className="mt-4 text-3xl md:text-4xl font-bold tracking-tight text-[#633D55]">
          Rise Into Your Potential.
        </h1>
        <p className="mt-3 text-sm md:text-base text-[#4B3A44] leading-relaxed">
          Upload your own books, notes, and syllabi. Create isolated learning
          workspaces for every subject and build a personalized study journey.
        </p>

        <div className="mt-7 flex flex-wrap gap-3">
          {!authLoading && user ? (
            <Link
              href={
                user.onboarding_completed && user.consents_required.length === 0
                  ? "/dashboard"
                  : "/onboarding"
              }
              className="rounded-lg bg-[#633D55] px-5 py-2.5 text-sm font-medium text-white hover:bg-[#513046]"
            >
              Continue to Dashboard
            </Link>
          ) : (
            <>
              <Link
                href="/register"
                className="rounded-lg bg-[#633D55] px-5 py-2.5 text-sm font-medium text-white hover:bg-[#513046]"
              >
                Create Free Account
              </Link>
              <Link
                href="/login"
                className="rounded-lg border border-[#633D55]/30 bg-white px-5 py-2.5 text-sm font-medium text-[#633D55] hover:bg-[#F5EFEC]"
              >
                Sign In
              </Link>
            </>
          )}
        </div>

        <div className="mt-8 rounded-xl border border-[#899B86]/40 bg-[#F7F3F1] px-4 py-3 text-xs">
          {health ? (
            <p className="text-[#3F5D3C] font-medium">
              Backend API connected ({health.service} v{health.version})
            </p>
          ) : healthError ? (
            <p className="text-[#8B2635]">
              Backend not reachable: {healthError}
            </p>
          ) : (
            <p className="text-[#5C4B55]">Checking backend API...</p>
          )}
        </div>
      </section>
    </main>
  );
}
