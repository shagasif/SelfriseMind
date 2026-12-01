"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ApiError } from "@/services/api";
import {
  createWorkspace,
  deleteWorkspace,
  listSubjects,
  listWorkspaces,
  restoreWorkspace,
  updateWorkspace,
} from "@/services/workspaces";
import type { SubjectItem, WorkspaceResponse } from "@/types/api";

export default function WorkspacesPage() {
  const [tab, setTab] = useState<"active" | "archived">("active");
  const [workspaces, setWorkspaces] = useState<WorkspaceResponse[]>([]);
  const [subjects, setSubjects] = useState<SubjectItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deletedId, setDeletedId] = useState<string | null>(null);

  const [showCreate, setShowCreate] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [learningGoal, setLearningGoal] = useState("");
  const [targetDate, setTargetDate] = useState("");
  const [creating, setCreating] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [wsRes, subjRes] = await Promise.all([
        listWorkspaces(tab),
        listSubjects({ featured: true }),
      ]);
      setWorkspaces(wsRes.items);
      setSubjects(subjRes.items);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load workspaces.");
    } finally {
      setLoading(false);
    }
  }, [tab]);

  useEffect(() => {
    let active = true;
    Promise.all([listWorkspaces(tab), listSubjects({ featured: true })])
      .then(([wsRes, subjRes]) => {
        if (!active) return;
        setWorkspaces(wsRes.items);
        setSubjects(subjRes.items);
        setError(null);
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
  }, [tab]);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    if (!name.trim()) return;

    setCreating(true);
    setError(null);
    try {
      await createWorkspace({
        name: name.trim(),
        description: description.trim() || null,
        subject_id: subjectId || null,
        learning_goal: learningGoal.trim() || null,
        target_date: targetDate || null,
      });
      setName("");
      setDescription("");
      setSubjectId("");
      setLearningGoal("");
      setTargetDate("");
      setShowCreate(false);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create workspace.");
    } finally {
      setCreating(false);
    }
  }

  async function handleArchiveToggle(ws: WorkspaceResponse) {
    setError(null);
    try {
      await updateWorkspace(ws.id, {
        status: ws.status === "active" ? "archived" : "active",
      });
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update workspace.");
    }
  }

  async function handleDelete(wsId: string) {
    setError(null);
    try {
      await deleteWorkspace(wsId);
      setDeletedId(wsId);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete workspace.");
    }
  }

  async function handleRestore() {
    if (!deletedId) return;
    setError(null);
    try {
      await restoreWorkspace(deletedId);
      setDeletedId(null);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to restore workspace.");
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[#633D55]">Learning Workspaces</h1>
          <p className="text-sm text-[#4B3A44] mt-1">
            Each book or course has its own isolated learning workspace.
          </p>
        </div>
        <Button onClick={() => setShowCreate((prev) => !prev)}>
          {showCreate ? "Cancel" : "+ New Workspace"}
        </Button>
      </div>

      {error && <Alert tone="error">{error}</Alert>}

      {deletedId && (
        <Alert tone="info" className="flex items-center justify-between gap-4">
          <span>Workspace moved to trash.</span>
          <Button variant="outline" onClick={() => void handleRestore()}>
            Undo Delete
          </Button>
        </Alert>
      )}

      {showCreate && (
        <Card>
          <h2 className="text-lg font-semibold text-[#633D55] mb-4">
            Create Learning Workspace
          </h2>
          <form onSubmit={handleCreate} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label htmlFor="wsName" className="block text-sm font-medium">
                  Workspace Name *
                </label>
                <input
                  id="wsName"
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Physics – Class 10"
                  className="mt-1 w-full rounded-lg border border-[#D8C8C0] px-3 py-2 text-sm focus:border-[#633D55] focus:outline-none"
                />
              </div>

              <div>
                <label htmlFor="wsSubject" className="block text-sm font-medium">
                  Subject (Optional)
                </label>
                <select
                  id="wsSubject"
                  value={subjectId}
                  onChange={(e) => setSubjectId(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-[#D8C8C0] bg-white px-3 py-2 text-sm focus:border-[#633D55] focus:outline-none"
                >
                  <option value="">Detect or choose later</option>
                  {subjects.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div>
              <label htmlFor="wsDesc" className="block text-sm font-medium">
                Description (Optional)
              </label>
              <input
                id="wsDesc"
                type="text"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="PTB textbook + class notes"
                className="mt-1 w-full rounded-lg border border-[#D8C8C0] px-3 py-2 text-sm focus:border-[#633D55] focus:outline-none"
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label htmlFor="wsGoal" className="block text-sm font-medium">
                  Learning Goal (Optional)
                </label>
                <input
                  id="wsGoal"
                  type="text"
                  value={learningGoal}
                  onChange={(e) => setLearningGoal(e.target.value)}
                  placeholder="Complete syllabus before board exams"
                  className="mt-1 w-full rounded-lg border border-[#D8C8C0] px-3 py-2 text-sm focus:border-[#633D55] focus:outline-none"
                />
              </div>

              <div>
                <label htmlFor="wsDate" className="block text-sm font-medium">
                  Target Date (Optional)
                </label>
                <input
                  id="wsDate"
                  type="date"
                  value={targetDate}
                  onChange={(e) => setTargetDate(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-[#D8C8C0] px-3 py-2 text-sm focus:border-[#633D55] focus:outline-none"
                />
              </div>
            </div>

            <Button type="submit" disabled={creating}>
              {creating ? "Creating..." : "Create Workspace"}
            </Button>
          </form>
        </Card>
      )}

      <div className="flex gap-2 border-b border-[#D8C8C0] pb-2">
        <button
          type="button"
          onClick={() => setTab("active")}
          className={`rounded-lg px-4 py-1.5 text-sm font-medium cursor-pointer ${
            tab === "active"
              ? "bg-[#633D55] text-white"
              : "text-[#4B3A44] hover:bg-white"
          }`}
        >
          Active
        </button>
        <button
          type="button"
          onClick={() => setTab("archived")}
          className={`rounded-lg px-4 py-1.5 text-sm font-medium cursor-pointer ${
            tab === "archived"
              ? "bg-[#633D55] text-white"
              : "text-[#4B3A44] hover:bg-white"
          }`}
        >
          Archived
        </button>
      </div>

      {loading ? (
        <Card>
          <p className="text-sm text-[#4B3A44]">Loading workspaces...</p>
        </Card>
      ) : workspaces.length === 0 ? (
        <Card className="text-center py-10">
          <p className="text-sm text-[#4B3A44]">
            {tab === "active"
              ? "No active workspaces yet. Create one to start organizing a book or course."
              : "No archived workspaces."}
          </p>
        </Card>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {workspaces.map((ws) => (
            <Card key={ws.id} className="flex flex-col justify-between gap-4">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <Link
                    href={`/workspaces/${ws.id}`}
                    className="text-lg font-semibold text-[#633D55] hover:underline"
                  >
                    {ws.name}
                  </Link>
                  <span className="rounded-full bg-[#899B86]/20 px-2.5 py-0.5 text-xs font-medium text-[#3F5D3C] shrink-0">
                    {ws.subject?.name ?? "Pending subject"}
                  </span>
                </div>
                {ws.description && (
                  <p className="mt-1 text-sm text-[#4B3A44]">{ws.description}</p>
                )}
                {ws.learning_goal && (
                  <p className="mt-2 text-xs text-[#5C4B55]">
                    Goal: {ws.learning_goal}
                  </p>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-2 pt-3 border-t border-[#F5EFEC]">
                <Link
                  href={`/workspaces/${ws.id}`}
                  className="rounded-lg bg-[#633D55] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#513046]"
                >
                  Open &amp; Settings
                </Link>
                <Button
                  variant="outline"
                  onClick={() => void handleArchiveToggle(ws)}
                  className="!px-3 !py-1.5 !text-xs"
                >
                  {ws.status === "active" ? "Archive" : "Unarchive"}
                </Button>
                <Button
                  variant="danger"
                  onClick={() => void handleDelete(ws.id)}
                  className="!px-3 !py-1.5 !text-xs ml-auto"
                >
                  Delete
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
