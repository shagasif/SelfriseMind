"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Alert } from "@/components/ui/Alert";
import { Card } from "@/components/ui/Card";
import { ApiError } from "@/services/api";
import { listSubjects } from "@/services/workspaces";
import type { SubjectItem } from "@/types/api";

export default function SubjectsPage() {
  const [query, setQuery] = useState("");
  const [subjects, setSubjects] = useState<SubjectItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const timer = setTimeout(() => {
      listSubjects({ q: query || undefined })
        .then((res) => {
          if (!active) return;
          setSubjects(res.items);
          setError(null);
        })
        .catch((err) => {
          if (!active) return;
          setError(err instanceof ApiError ? err.message : "Failed to load subjects.");
        })
        .finally(() => {
          if (active) setLoading(false);
        });
    }, 150);

    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [query]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-[#633D55]">Explore Subjects</h1>
        <p className="text-sm text-[#4B3A44] mt-1">
          Featured subjects and any custom subjects you add to your workspaces.
        </p>
      </div>

      <div>
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search subjects (e.g., Physics, Urdu, Arabic)..."
          className="w-full max-w-md rounded-lg border border-[#D8C8C0] bg-white px-3.5 py-2 text-sm focus:border-[#633D55] focus:outline-none"
        />
      </div>

      {error && <Alert tone="error">{error}</Alert>}

      {loading ? (
        <Card>
          <p className="text-sm text-[#4B3A44]">Loading subjects...</p>
        </Card>
      ) : subjects.length === 0 ? (
        <Card>
          <p className="text-sm text-[#4B3A44]">
            No matching subjects found. You can still add any custom subject when
            creating or configuring a workspace.
          </p>
        </Card>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4">
          {subjects.map((subject) => (
            <Card key={subject.id} className="flex flex-col justify-between gap-3">
              <div>
                <h2 className="font-semibold text-[#633D55]">{subject.name}</h2>
                <p className="text-xs text-[#4B3A44] mt-1">
                  {subject.is_featured ? "Featured Subject" : "Custom Subject"}
                </p>
              </div>
              <Link
                href="/workspaces"
                className="text-xs font-semibold text-[#3F5D3C] hover:underline"
              >
                Create workspace for {subject.name} →
              </Link>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
