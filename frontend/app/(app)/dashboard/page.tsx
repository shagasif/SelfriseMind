"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Alert } from "@/components/ui/Alert";
import { Card } from "@/components/ui/Card";
import { useAuth } from "@/hooks/useAuth";
import { ApiError } from "@/services/api";
import { listWorkspaces } from "@/services/workspaces";
import type { WorkspaceResponse } from "@/types/api";

export default function DashboardPage() {
  const { user } = useAuth();
  const [workspaces, setWorkspaces] = useState<WorkspaceResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    listWorkspaces("active")
      .then((res) => {
        if (!active) return;
        setWorkspaces(res.items);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof ApiError ? err.message : "Failed to load workspaces.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[#633D55]">
            Welcome back, {user?.profile?.display_name ?? "Learner"}
          </h1>
          <p className="text-sm text-[#4B3A44] mt-1">
            Manage your isolated learning workspaces and track your progress.
          </p>
        </div>
        <Link
          href="/workspaces"
          className="rounded-lg bg-[#633D55] px-4 py-2 text-sm font-medium text-white hover:bg-[#513046]"
        >
          Manage Workspaces
        </Link>
      </div>

      {error && <Alert tone="error">{error}</Alert>}

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Card>
          <p className="text-xs font-medium uppercase tracking-wider text-[#4B3A44]">
            Active Workspaces
          </p>
          <p className="mt-2 text-3xl font-bold text-[#633D55]">
            {loading ? "—" : workspaces.length}
          </p>
        </Card>
        <Card>
          <p className="text-xs font-medium uppercase tracking-wider text-[#4B3A44]">
            Preferred Language
          </p>
          <p className="mt-2 text-xl font-semibold text-[#2A1B24]">
            {user?.profile?.preferred_language?.toUpperCase() ?? "EN"}
          </p>
        </Card>
        <Card>
          <p className="text-xs font-medium uppercase tracking-wider text-[#4B3A44]">
            Upcoming Modules
          </p>
          <p className="mt-2 text-sm text-[#3F5D3C] font-medium">
            Materials, AI Teacher &amp; Smart Tests coming in Phases 3–5
          </p>
        </Card>
      </div>

      <Card>
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-[#633D55]">
            Your Learning Workspaces
          </h2>
          <Link
            href="/workspaces"
            className="text-sm font-medium text-[#633D55] hover:underline"
          >
            View all →
          </Link>
        </div>

        {loading ? (
          <p className="text-sm text-[#4B3A44]">Loading workspaces...</p>
        ) : workspaces.length === 0 ? (
          <div className="rounded-xl border border-dashed border-[#D8C8C0] p-6 text-center">
            <p className="text-sm text-[#4B3A44]">
              You don&apos;t have any learning workspaces yet.
            </p>
            <Link
              href="/workspaces"
              className="mt-3 inline-flex rounded-lg bg-[#899B86] px-4 py-2 text-sm font-medium text-white hover:bg-[#768873]"
            >
              Create Your First Workspace
            </Link>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {workspaces.slice(0, 4).map((ws) => (
              <Link
                key={ws.id}
                href={`/workspaces/${ws.id}`}
                className="block rounded-xl border border-[#D8C8C0] p-4 hover:border-[#633D55] transition-colors bg-[#FAF7F5]"
              >
                <div className="flex items-start justify-between gap-2">
                  <h3 className="font-semibold text-[#2A1B24]">{ws.name}</h3>
                  <span className="rounded-full bg-[#899B86]/20 px-2.5 py-0.5 text-xs font-medium text-[#3F5D3C]">
                    {ws.subject?.name ?? "Subject pending"}
                  </span>
                </div>
                {ws.description && (
                  <p className="mt-1 text-xs text-[#4B3A44] line-clamp-2">
                    {ws.description}
                  </p>
                )}
              </Link>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
