"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ApiError } from "@/services/api";
import {
  confirmWorkspaceSubject,
  deleteWorkspace,
  getWorkspace,
  getWorkspaceSettings,
  listSubjects,
  updateWorkspace,
  updateWorkspaceSettings,
} from "@/services/workspaces";
import type {
  AnswerMode,
  LearnerLevel,
  SubjectItem,
  SupportedLanguage,
  WorkspaceResponse,
} from "@/types/api";

const WEEKDAYS = [
  { day: 1, label: "Mon" },
  { day: 2, label: "Tue" },
  { day: 3, label: "Wed" },
  { day: 4, label: "Thu" },
  { day: 5, label: "Fri" },
  { day: 6, label: "Sat" },
  { day: 7, label: "Sun" },
];

export default function WorkspaceDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const workspaceId = params.id;

  const [workspace, setWorkspace] = useState<WorkspaceResponse | null>(null);
  const [subjects, setSubjects] = useState<SubjectItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  // Workspace details state
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [learningGoal, setLearningGoal] = useState("");
  const [targetDate, setTargetDate] = useState("");
  const [savingDetails, setSavingDetails] = useState(false);

  // Subject confirmation state
  const [selectedSubjectId, setSelectedSubjectId] = useState("");
  const [customSubject, setCustomSubject] = useState("");
  const [savingSubject, setSavingSubject] = useState(false);

  // Settings state
  const [answerMode, setAnswerMode] = useState<AnswerMode>("mixed_labeled");
  const [explanationLanguage, setExplanationLanguage] = useState<SupportedLanguage | "">("");
  const [learnerLevel, setLearnerLevel] = useState<LearnerLevel | "">("");
  const [dailyMinutes, setDailyMinutes] = useState("45");
  const [studyDays, setStudyDays] = useState<number[]>([1, 2, 3, 4, 5, 6]);
  const [savingSettings, setSavingSettings] = useState(false);

  useEffect(() => {
    let active = true;
    Promise.all([
      getWorkspace(workspaceId),
      getWorkspaceSettings(workspaceId),
      listSubjects({ featured: true }),
    ])
      .then(([ws, wsSettings, subjList]) => {
        if (!active) return;
        setWorkspace(ws);
        setName(ws.name);
        setDescription(ws.description ?? "");
        setLearningGoal(ws.learning_goal ?? "");
        setTargetDate(ws.target_date ?? "");
        setSelectedSubjectId(ws.subject?.id ?? "");

        setAnswerMode(wsSettings.answer_mode);
        setExplanationLanguage(wsSettings.explanation_language ?? "");
        setLearnerLevel(wsSettings.learner_level ?? "");
        setDailyMinutes(
          wsSettings.daily_study_minutes !== null
            ? String(wsSettings.daily_study_minutes)
            : ""
        );
        setStudyDays(wsSettings.study_days);
        setSubjects(subjList.items);
        setError(null);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof ApiError ? err.message : "Failed to load workspace.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [workspaceId]);

  async function handleSaveDetails(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    setSavingDetails(true);
    try {
      const updated = await updateWorkspace(workspaceId, {
        name: name.trim(),
        description: description.trim() || null,
        learning_goal: learningGoal.trim() || null,
        target_date: targetDate || null,
      });
      setWorkspace(updated);
      setSuccess("Workspace details saved.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save workspace.");
    } finally {
      setSavingDetails(false);
    }
  }

  async function handleConfirmSubject(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    if (!customSubject.trim() && !selectedSubjectId) {
      setError("Select a subject or enter a custom subject name.");
      return;
    }

    setSavingSubject(true);
    try {
      const updated = await confirmWorkspaceSubject(
        workspaceId,
        customSubject.trim()
          ? { new_subject_name: customSubject.trim() }
          : { subject_id: selectedSubjectId }
      );
      setWorkspace(updated);
      setCustomSubject("");
      setSuccess("Workspace subject confirmed.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to confirm subject.");
    } finally {
      setSavingSubject(false);
    }
  }

  function toggleStudyDay(day: number) {
    setStudyDays((prev) =>
      prev.includes(day)
        ? prev.length > 1
          ? prev.filter((d) => d !== day)
          : prev
        : [...prev, day].sort((a, b) => a - b)
    );
  }

  async function handleSaveSettings(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    setSavingSettings(true);
    try {
      await updateWorkspaceSettings(workspaceId, {
        answer_mode: answerMode,
        explanation_language: explanationLanguage || null,
        learner_level: learnerLevel || null,
        daily_study_minutes: dailyMinutes ? Number(dailyMinutes) : null,
        study_days: studyDays,
      });
      setSuccess("Workspace settings saved.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save settings.");
    } finally {
      setSavingSettings(false);
    }
  }

  async function handleDelete() {
    setError(null);
    try {
      await deleteWorkspace(workspaceId);
      router.replace("/workspaces");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete workspace.");
    }
  }

  if (loading) {
    return (
      <Card>
        <p className="text-sm text-[#4B3A44]">Loading workspace...</p>
      </Card>
    );
  }

  if (!workspace) {
    return (
      <div className="space-y-4">
        <Alert tone="error">{error ?? "Workspace not found."}</Alert>
        <Link href="/workspaces" className="text-sm font-medium text-[#633D55] hover:underline">
          ← Back to Workspaces
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-3xl">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <Link href="/workspaces" className="text-xs font-semibold text-[#633D55] hover:underline">
            ← Back to Workspaces
          </Link>
          <h1 className="mt-2 text-2xl font-bold text-[#633D55]">{workspace.name}</h1>
          <p className="text-xs text-[#4B3A44] mt-1">
            Status: <strong className="capitalize">{workspace.status}</strong> · Subject:{" "}
            <strong>{workspace.subject?.name ?? "Pending"}</strong> ({workspace.subject_status})
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            href={`/materials?workspace=${workspace.id}`}
            className="inline-flex items-center rounded-lg bg-[#899B86] px-4 py-2 text-sm font-medium text-white hover:bg-[#768873]"
          >
            Manage Materials
          </Link>
          <Button variant="danger" onClick={() => void handleDelete()}>
            Delete Workspace
          </Button>
        </div>
      </div>

      {error && <Alert tone="error">{error}</Alert>}
      {success && <Alert tone="success">{success}</Alert>}

      <Card>
        <h2 className="text-lg font-semibold text-[#633D55] mb-4">Workspace Details</h2>
        <form onSubmit={handleSaveDetails} className="space-y-4">
          <div>
            <label htmlFor="name" className="block text-sm font-medium">
              Name
            </label>
            <input
              id="name"
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#D8C8C0] px-3 py-2 text-sm focus:border-[#633D55] focus:outline-none"
            />
          </div>
          <div>
            <label htmlFor="description" className="block text-sm font-medium">
              Description
            </label>
            <input
              id="description"
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#D8C8C0] px-3 py-2 text-sm focus:border-[#633D55] focus:outline-none"
            />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="goal" className="block text-sm font-medium">
                Learning Goal
              </label>
              <input
                id="goal"
                type="text"
                value={learningGoal}
                onChange={(e) => setLearningGoal(e.target.value)}
                className="mt-1 w-full rounded-lg border border-[#D8C8C0] px-3 py-2 text-sm focus:border-[#633D55] focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="targetDate" className="block text-sm font-medium">
                Target Date
              </label>
              <input
                id="targetDate"
                type="date"
                value={targetDate}
                onChange={(e) => setTargetDate(e.target.value)}
                className="mt-1 w-full rounded-lg border border-[#D8C8C0] px-3 py-2 text-sm focus:border-[#633D55] focus:outline-none"
              />
            </div>
          </div>
          <Button type="submit" disabled={savingDetails}>
            {savingDetails ? "Saving..." : "Save Details"}
          </Button>
        </form>
      </Card>

      <Card>
        <h2 className="text-lg font-semibold text-[#633D55] mb-4">Subject Assignment</h2>
        <form onSubmit={handleConfirmSubject} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="subjectSelect" className="block text-sm font-medium">
                Choose Featured Subject
              </label>
              <select
                id="subjectSelect"
                value={selectedSubjectId}
                onChange={(e) => {
                  setSelectedSubjectId(e.target.value);
                  setCustomSubject("");
                }}
                className="mt-1 w-full rounded-lg border border-[#D8C8C0] bg-white px-3 py-2 text-sm focus:border-[#633D55] focus:outline-none"
              >
                <option value="">Select subject...</option>
                {subjects.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="customSubject" className="block text-sm font-medium">
                Or Enter Custom Subject
              </label>
              <input
                id="customSubject"
                type="text"
                value={customSubject}
                onChange={(e) => setCustomSubject(e.target.value)}
                placeholder="e.g., Sarf and Nahw"
                className="mt-1 w-full rounded-lg border border-[#D8C8C0] px-3 py-2 text-sm focus:border-[#633D55] focus:outline-none"
              />
            </div>
          </div>
          <Button type="submit" variant="secondary" disabled={savingSubject}>
            {savingSubject ? "Confirming..." : "Confirm Subject"}
          </Button>
        </form>
      </Card>

      <Card>
        <h2 className="text-lg font-semibold text-[#633D55] mb-4">Workspace Settings</h2>
        <form onSubmit={handleSaveSettings} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="answerMode" className="block text-sm font-medium">
                AI Answer Mode
              </label>
              <select
                id="answerMode"
                value={answerMode}
                onChange={(e) => setAnswerMode(e.target.value as AnswerMode)}
                className="mt-1 w-full rounded-lg border border-[#D8C8C0] bg-white px-3 py-2 text-sm focus:border-[#633D55] focus:outline-none"
              >
                <option value="mixed_labeled">
                  Book + General Knowledge (Labelled)
                </option>
                <option value="source_only">Book / Uploaded Materials Only</option>
              </select>
            </div>

            <div>
              <label htmlFor="expLang" className="block text-sm font-medium">
                Explanation Language Override
              </label>
              <select
                id="expLang"
                value={explanationLanguage}
                onChange={(e) =>
                  setExplanationLanguage(e.target.value as SupportedLanguage | "")
                }
                className="mt-1 w-full rounded-lg border border-[#D8C8C0] bg-white px-3 py-2 text-sm focus:border-[#633D55] focus:outline-none"
              >
                <option value="">Use profile default</option>
                <option value="en">English</option>
                <option value="ur">Urdu (اردو)</option>
                <option value="roman_ur">Roman Urdu</option>
                <option value="ar">Arabic (العربية)</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="learnerLevel" className="block text-sm font-medium">
                Learner Level
              </label>
              <select
                id="learnerLevel"
                value={learnerLevel}
                onChange={(e) => setLearnerLevel(e.target.value as LearnerLevel | "")}
                className="mt-1 w-full rounded-lg border border-[#D8C8C0] bg-white px-3 py-2 text-sm focus:border-[#633D55] focus:outline-none"
              >
                <option value="">Not set</option>
                <option value="beginner">Beginner</option>
                <option value="intermediate">Intermediate</option>
                <option value="advanced">Advanced</option>
              </select>
            </div>

            <div>
              <label htmlFor="dailyMinutes" className="block text-sm font-medium">
                Daily Study Minutes (5–600)
              </label>
              <input
                id="dailyMinutes"
                type="number"
                min={5}
                max={600}
                value={dailyMinutes}
                onChange={(e) => setDailyMinutes(e.target.value)}
                className="mt-1 w-full rounded-lg border border-[#D8C8C0] px-3 py-2 text-sm focus:border-[#633D55] focus:outline-none"
              />
            </div>
          </div>

          <div>
            <p className="text-sm font-medium mb-2">Study Days</p>
            <div className="flex flex-wrap gap-2">
              {WEEKDAYS.map((w) => {
                const selected = studyDays.includes(w.day);
                return (
                  <button
                    key={w.day}
                    type="button"
                    onClick={() => toggleStudyDay(w.day)}
                    className={`rounded-lg px-3 py-1.5 text-xs font-medium border cursor-pointer ${
                      selected
                        ? "bg-[#633D55] text-white border-[#633D55]"
                        : "bg-white text-[#4B3A44] border-[#D8C8C0]"
                    }`}
                  >
                    {w.label}
                  </button>
                );
              })}
            </div>
          </div>

          <Button type="submit" disabled={savingSettings}>
            {savingSettings ? "Saving..." : "Save Settings"}
          </Button>
        </form>
      </Card>
    </div>
  );
}
