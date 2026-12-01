"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ApiError } from "@/services/api";
import {
  confirmTopics,
  correctMaterialPage,
  createTopic,
  deleteMaterial,
  deleteTopic,
  downloadMaterial,
  getMaterialStatus,
  getTopicTree,
  listMaterialPages,
  listMaterials,
  retryMaterial,
  retryMaterialPage,
  searchMaterials,
  updateMaterial,
  updateTopic,
  uploadMaterialSmart,
} from "@/services/materials";
import { listWorkspaces } from "@/services/workspaces";
import {
  getNextPageBatchRange,
  mergeMaterialPages,
  PAGE_BATCH_SIZE,
} from "@/lib/materialPages";
import type {
  DocumentPageResponse,
  MaterialCategory,
  MaterialResponse,
  MaterialStatusResponse,
  MaterialType,
  SearchResultItem,
  TopicNodeResponse,
  TopicType,
  WorkspaceResponse,
} from "@/types/api";

function renderHighlightedSnippet(snippet: string) {
  const parts = snippet.split(/(<b>.*?<\/b>)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("<b>") && part.endsWith("</b>")) {
      return (
        <mark
          key={idx}
          className="rounded bg-[#899B86]/30 px-1 font-semibold text-[#2A1B24]"
        >
          {part.slice(3, -4)}
        </mark>
      );
    }
    return <span key={idx}>{part}</span>;
  });
}

function MaterialStatusBadges({ mat }: { mat: MaterialResponse }) {
  const primaryBadge: Record<string, { text: string; style: string }> = {
    awaiting_upload: { text: "Processing", style: "bg-[#633D55]/15 text-[#633D55]" },
    queued: { text: "Processing", style: "bg-[#633D55]/15 text-[#633D55]" },
    processing: { text: "Processing", style: "bg-[#633D55]/15 text-[#633D55]" },
    ready: { text: "Successfully Uploaded", style: "bg-[#899B86]/25 text-[#3F5D3C]" },
    needs_review: { text: "Successfully Uploaded", style: "bg-[#899B86]/25 text-[#3F5D3C]" },
    failed: { text: "Upload Failed", style: "bg-[#FDF2F4] text-[#8B2635]" },
  };
  const primary = primaryBadge[mat.processing_status] ?? {
    text: mat.processing_status.replace("_", " "),
    style: "bg-[#D8C8C0]/50 text-[#4B3A44]",
  };

  return (
    <div className="flex flex-wrap items-center gap-1.5">
      <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${primary.style}`}>
        {primary.text}
      </span>
      {mat.processing_status === "needs_review" && (
        <span className="rounded-full px-2.5 py-0.5 text-xs font-semibold bg-amber-100 text-amber-800">
          Needs Review
        </span>
      )}
    </div>
  );
}

export default function MaterialsPage() {
  const searchParams = useSearchParams();
  const initialWsParam = searchParams.get("workspace");

  const [workspaces, setWorkspaces] = useState<WorkspaceResponse[]>([]);
  const [selectedWsId, setSelectedWsId] = useState<string>("");
  const [loadingWorkspaces, setLoadingWorkspaces] = useState(true);

  const [activeTab, setActiveTab] = useState<"materials" | "topics" | "search">(
    "materials"
  );
  const [categoryFilter, setCategoryFilter] = useState<"all" | MaterialCategory>("all");
  const [materials, setMaterials] = useState<MaterialResponse[]>([]);
  const [statusDetails, setStatusDetails] = useState<Record<string, MaterialStatusResponse>>({});
  const [topics, setTopics] = useState<TopicNodeResponse[]>([]);
  const [loadingContent, setLoadingContent] = useState(false);

  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  // Upload state
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploadTitle, setUploadTitle] = useState("");
  const [uploadCategory, setUploadCategory] = useState<MaterialCategory>("learning");
  const [uploadType, setUploadType] = useState<MaterialType>("book");
  const [uploading, setUploading] = useState(false);
  const [uploadProgressPct, setUploadProgressPct] = useState<number | null>(null);
  const [retryingPage, setRetryingPage] = useState(false);

  // Rename material state
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [renameTitle, setRenameTitle] = useState("");

  // Page viewer/editor state
  const [viewingMaterial, setViewingMaterial] = useState<MaterialResponse | null>(null);
  const [pages, setPages] = useState<DocumentPageResponse[]>([]);
  const [totalPagesCount, setTotalPagesCount] = useState<number>(0);
  const [loadingPages, setLoadingPages] = useState(false);
  const [loadingMorePages, setLoadingMorePages] = useState(false);
  const [pagesError, setPagesError] = useState<string | null>(null);
  const [activePageNum, setActivePageNum] = useState<number>(1);
  const [editedText, setEditedText] = useState("");
  const [savingPage, setSavingPage] = useState(false);

  // Topic creation/edit state
  const [newTopicTitle, setNewTopicTitle] = useState("");
  const [newTopicType, setNewTopicType] = useState<TopicType>("chapter");
  const [newTopicParentId, setNewTopicParentId] = useState("");
  const [editingTopicId, setEditingTopicId] = useState<string | null>(null);
  const [editingTopicTitle, setEditingTopicTitle] = useState("");

  // Search state
  const [searchQuery, setSearchQuery] = useState("");
  const [searchMaterialId, setSearchMaterialId] = useState("");
  const [searchResults, setSearchResults] = useState<SearchResultItem[] | null>(null);
  const [searching, setSearching] = useState(false);

  // Load user's workspaces
  useEffect(() => {
    let active = true;
    listWorkspaces("active")
      .then((res) => {
        if (!active) return;
        setWorkspaces(res.items);
        if (res.items.length > 0) {
          const matched =
            initialWsParam && res.items.some((w) => w.id === initialWsParam)
              ? initialWsParam
              : res.items[0].id;
          setSelectedWsId(matched);
        }
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof ApiError ? err.message : "Failed to load workspaces.");
      })
      .finally(() => {
        if (active) setLoadingWorkspaces(false);
      });
    return () => {
      active = false;
    };
  }, [initialWsParam]);

  const refreshWorkspaceData = useCallback(
    async (wsId: string, cat: "all" | MaterialCategory) => {
      const [matRes, topicRes] = await Promise.all([
        listMaterials(wsId, cat === "all" ? undefined : cat),
        getTopicTree(wsId),
      ]);
      setMaterials(matRes.items);
      setTopics(topicRes.items);
      const needsDetail = matRes.items.filter(
        (m) => m.processing_status === "needs_review" || m.processing_status === "processing"
      );
      if (needsDetail.length > 0) {
        const entries = await Promise.all(
          needsDetail.map(async (m) => [m.id, await getMaterialStatus(wsId, m.id)] as const)
        );
        setStatusDetails(Object.fromEntries(entries));
      } else {
        setStatusDetails({});
      }
    },
    []
  );

  // Load materials and topics when workspace or filter changes
  useEffect(() => {
    if (!selectedWsId) return;
    let active = true;
    Promise.all([
      listMaterials(selectedWsId, categoryFilter === "all" ? undefined : categoryFilter),
      getTopicTree(selectedWsId),
    ])
      .then(async ([matRes, topicRes]) => {
        if (!active) return;
        setMaterials(matRes.items);
        setTopics(topicRes.items);
        setError(null);
        const needsDetail = matRes.items.filter(
          (m) => m.processing_status === "needs_review" || m.processing_status === "processing"
        );
        if (needsDetail.length > 0) {
          const entries = await Promise.all(
            needsDetail.map(async (m) => [m.id, await getMaterialStatus(selectedWsId, m.id)] as const)
          );
          if (active) setStatusDetails(Object.fromEntries(entries));
        } else {
          setStatusDetails({});
        }
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof ApiError ? err.message : "Failed to load materials.");
      })
      .finally(() => {
        if (active) setLoadingContent(false);
      });
    return () => {
      active = false;
    };
  }, [selectedWsId, categoryFilter]);

  // Poll while any material is queued or processing
  useEffect(() => {
    if (!selectedWsId) return;
    const hasPending = materials.some(
      (m) => m.processing_status === "queued" || m.processing_status === "processing"
    );
    if (!hasPending) return;

    const timer = setTimeout(() => {
      void refreshWorkspaceData(selectedWsId, categoryFilter);
    }, 2000);
    return () => clearTimeout(timer);
  }, [selectedWsId, materials, categoryFilter, refreshWorkspaceData]);

  async function handleUpload(e: FormEvent) {
    e.preventDefault();
    if (!selectedWsId || !selectedFile) {
      setError("Please select a PDF or DOCX file.");
      return;
    }
    if (!uploadTitle.trim()) {
      setError("Please enter a material title.");
      return;
    }

    setUploading(true);
    setUploadProgressPct(0);
    setError(null);
    setSuccess(null);
    try {
      await uploadMaterialSmart(
        selectedWsId,
        {
          file: selectedFile,
          title: uploadTitle.trim(),
          material_category: uploadCategory,
          material_type: uploadType,
        },
        (pct) => setUploadProgressPct(pct)
      );
      setSelectedFile(null);
      setUploadTitle("");
      if (fileInputRef.current) fileInputRef.current.value = "";
      setSuccess("Material uploaded and queued for processing.");
      await refreshWorkspaceData(selectedWsId, categoryFilter);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Upload failed.");
    } finally {
      setUploading(false);
      setUploadProgressPct(null);
    }
  }

  async function handleRetry(materialId: string) {
    setError(null);
    setSuccess(null);
    try {
      await retryMaterial(selectedWsId, materialId);
      setSuccess("Re-processing queued.");
      await refreshWorkspaceData(selectedWsId, categoryFilter);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Retry failed.");
    }
  }

  async function handleDeleteMaterial(materialId: string) {
    setError(null);
    setSuccess(null);
    try {
      await deleteMaterial(selectedWsId, materialId);
      if (viewingMaterial?.id === materialId) {
        setViewingMaterial(null);
        setPages([]);
      }
      setSuccess("Material deleted.");
      await refreshWorkspaceData(selectedWsId, categoryFilter);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Delete failed.");
    }
  }

  async function handleRenameMaterial(e: FormEvent) {
    e.preventDefault();
    if (!renamingId || !renameTitle.trim()) return;
    setError(null);
    try {
      await updateMaterial(selectedWsId, renamingId, { title: renameTitle.trim() });
      setRenamingId(null);
      setRenameTitle("");
      setSuccess("Material renamed.");
      await refreshWorkspaceData(selectedWsId, categoryFilter);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Rename failed.");
    }
  }

  async function openPageViewer(mat: MaterialResponse) {
    setViewingMaterial(mat);
    setPages([]);
    setTotalPagesCount(0);
    setLoadingPages(true);
    setPagesError(null);
    setError(null);
    try {
      const res = await listMaterialPages(selectedWsId, mat.id, 1, PAGE_BATCH_SIZE);
      const merged = mergeMaterialPages([], res.items);
      setPages(merged);
      setTotalPagesCount(res.total_pages);
      if (merged.length > 0) {
        setActivePageNum(merged[0].page_number);
        setEditedText(merged[0].text);
      } else {
        setEditedText("");
      }
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : "Failed to load pages.";
      setPagesError(msg);
      setError(msg);
    } finally {
      setLoadingPages(false);
    }
  }

  async function loadMorePages() {
    if (!viewingMaterial || loadingMorePages) return;
    const nextRange = getNextPageBatchRange(pages, totalPagesCount, PAGE_BATCH_SIZE);
    if (!nextRange) return;

    setLoadingMorePages(true);
    setPagesError(null);
    try {
      const res = await listMaterialPages(
        selectedWsId,
        viewingMaterial.id,
        nextRange.fromPage,
        nextRange.toPage
      );
      setPages((prev) => mergeMaterialPages(prev, res.items));
      setTotalPagesCount(res.total_pages);
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : "Failed to load more pages.";
      setPagesError(msg);
    } finally {
      setLoadingMorePages(false);
    }
  }

  function selectPage(page: DocumentPageResponse) {
    setActivePageNum(page.page_number);
    setEditedText(page.text);
  }

  async function handleSavePageCorrection(e: FormEvent) {
    e.preventDefault();
    if (!viewingMaterial || !editedText.trim()) return;
    setSavingPage(true);
    setError(null);
    setSuccess(null);
    try {
      const updated = await correctMaterialPage(
        selectedWsId,
        viewingMaterial.id,
        activePageNum,
        editedText
      );
      setPages((prev) =>
        prev.map((p) => (p.page_number === updated.page_number ? updated : p))
      );
      setSuccess(`Page ${activePageNum} text saved and re-indexed for search.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save page correction.");
    } finally {
      setSavingPage(false);
    }
  }

  async function handleCreateTopic(e: FormEvent) {
    e.preventDefault();
    if (!newTopicTitle.trim()) return;
    setError(null);
    try {
      await createTopic(selectedWsId, {
        title: newTopicTitle.trim(),
        topic_type: newTopicType,
        parent_topic_id: newTopicParentId || null,
      });
      setNewTopicTitle("");
      setNewTopicParentId("");
      setSuccess("Topic added.");
      await refreshWorkspaceData(selectedWsId, categoryFilter);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to add topic.");
    }
  }

  async function handleSaveTopicEdit(topicId: string) {
    if (!editingTopicTitle.trim()) return;
    setError(null);
    try {
      await updateTopic(selectedWsId, topicId, { title: editingTopicTitle.trim() });
      setEditingTopicId(null);
      setEditingTopicTitle("");
      setSuccess("Topic updated.");
      await refreshWorkspaceData(selectedWsId, categoryFilter);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update topic.");
    }
  }

  async function handleDeleteTopic(topicId: string) {
    setError(null);
    try {
      await deleteTopic(selectedWsId, topicId);
      setSuccess("Topic removed.");
      await refreshWorkspaceData(selectedWsId, categoryFilter);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete topic.");
    }
  }

  async function handleConfirmAllTopics() {
    setError(null);
    try {
      const res = await confirmTopics(selectedWsId, { confirm_all: true });
      setSuccess(`Confirmed ${res.confirmed} topic(s).`);
      await refreshWorkspaceData(selectedWsId, categoryFilter);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to confirm topics.");
    }
  }

  async function handleSearch(e: FormEvent) {
    e.preventDefault();
    if (!searchQuery.trim()) return;
    setSearching(true);
    setError(null);
    try {
      const res = await searchMaterials(
        selectedWsId,
        searchQuery.trim(),
        searchMaterialId || undefined
      );
      setSearchResults(res.items);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Search failed.");
    } finally {
      setSearching(false);
    }
  }

  function renderTopicNode(node: TopicNodeResponse, level = 0) {
    const isEditing = editingTopicId === node.id;
    return (
      <div
        key={node.id}
        className="border-l-2 border-[#D8C8C0] pl-3 py-1.5"
        style={{ marginLeft: `${level * 12}px` }}
      >
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-[#FAF7F5] px-3 py-2 border border-[#D8C8C0]/70">
          {isEditing ? (
            <div className="flex flex-1 items-center gap-2">
              <input
                type="text"
                value={editingTopicTitle}
                onChange={(e) => setEditingTopicTitle(e.target.value)}
                className="flex-1 rounded border border-[#633D55] px-2 py-1 text-sm"
              />
              <Button
                onClick={() => void handleSaveTopicEdit(node.id)}
                className="!px-2.5 !py-1 !text-xs"
              >
                Save
              </Button>
              <Button
                variant="outline"
                onClick={() => setEditingTopicId(null)}
                className="!px-2.5 !py-1 !text-xs"
              >
                Cancel
              </Button>
            </div>
          ) : (
            <>
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-semibold uppercase text-[#633D55]">
                  {node.topic_type}
                </span>
                <span className="text-sm font-medium text-[#2A1B24]">
                  {node.title}
                </span>
                {node.sources.length > 0 && node.sources[0].start_page !== null && (
                  <span className="text-xs text-[#4B3A44]">
                    (p. {node.sources[0].start_page}
                    {node.sources[0].end_page &&
                    node.sources[0].end_page !== node.sources[0].start_page
                      ? `–${node.sources[0].end_page}`
                      : ""}
                    )
                  </span>
                )}
                <span
                  className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                    node.is_confirmed
                      ? "bg-[#899B86]/25 text-[#3F5D3C]"
                      : "bg-[#D8C8C0]/60 text-[#4B3A44]"
                  }`}
                >
                  {node.is_confirmed ? "Confirmed" : "Detected"}
                </span>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setEditingTopicId(node.id);
                    setEditingTopicTitle(node.title);
                  }}
                  className="text-xs font-medium text-[#633D55] hover:underline cursor-pointer"
                >
                  Rename
                </button>
                <button
                  type="button"
                  onClick={() => void handleDeleteTopic(node.id)}
                  className="text-xs font-medium text-[#8B2635] hover:underline cursor-pointer"
                >
                  Delete
                </button>
              </div>
            </>
          )}
        </div>
        {node.children.map((child) => renderTopicNode(child, level + 1))}
      </div>
    );
  }

  if (loadingWorkspaces) {
    return (
      <Card>
        <p className="text-sm text-[#4B3A44]">Loading workspaces...</p>
      </Card>
    );
  }

  if (workspaces.length === 0) {
    return (
      <Card className="max-w-xl text-center py-8">
        <h1 className="text-xl font-bold text-[#633D55]">No Active Workspaces</h1>
        <p className="mt-2 text-sm text-[#4B3A44]">
          Create a learning workspace first before uploading books or notes.
        </p>
        <Link
          href="/workspaces"
          className="mt-4 inline-flex rounded-lg bg-[#633D55] px-4 py-2 text-sm font-medium text-white hover:bg-[#513046]"
        >
          Create a Workspace
        </Link>
      </Card>
    );
  }

  const activePageObj = pages.find((p) => p.page_number === activePageNum) ?? null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[#633D55]">My Learning Materials</h1>
          <p className="text-sm text-[#4B3A44] mt-1">
            Upload PDF (up to 500 MB, 1,000 pages), DOCX (100 MB), or Images (20 MB) — 5 files / 2 GB per workspace.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <label htmlFor="workspaceSelect" className="text-xs font-semibold text-[#4B3A44]">
            Workspace:
          </label>
          <select
            id="workspaceSelect"
            value={selectedWsId}
            onChange={(e) => {
              setSelectedWsId(e.target.value);
              setViewingMaterial(null);
              setPages([]);
              setSearchResults(null);
            }}
            className="rounded-lg border border-[#D8C8C0] bg-white px-3 py-2 text-sm font-medium text-[#633D55] focus:border-[#633D55] focus:outline-none"
          >
            {workspaces.map((ws) => (
              <option key={ws.id} value={ws.id}>
                {ws.name}
              </option>
            ))}
          </select>
        </div>
      </div>

      {error && <Alert tone="error">{error}</Alert>}
      {success && <Alert tone="success">{success}</Alert>}

      {/* Upload Form */}
      <Card>
        <h2 className="text-base font-semibold text-[#633D55] mb-3">
          Upload Study Material
        </h2>
        <form onSubmit={handleUpload} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div>
              <label htmlFor="matFile" className="block text-xs font-medium mb-1">
                PDF, DOCX, or Image *
              </label>
              <input
                ref={fileInputRef}
                id="matFile"
                type="file"
                accept=".pdf,.docx,.png,.jpg,.jpeg,.webp"
                onChange={(e) => {
                  const f = e.target.files?.[0] ?? null;
                  setSelectedFile(f);
                  if (f && !uploadTitle) {
                    setUploadTitle(f.name.replace(/\.[^.]+$/, ""));
                  }
                }}
                className="w-full text-xs text-[#4B3A44] file:mr-2 file:rounded-lg file:border-0 file:bg-[#633D55] file:px-3 file:py-1.5 file:text-xs file:font-medium file:text-white hover:file:bg-[#513046]"
              />
            </div>

            <div>
              <label htmlFor="matTitle" className="block text-xs font-medium mb-1">
                Title *
              </label>
              <input
                id="matTitle"
                type="text"
                required
                value={uploadTitle}
                onChange={(e) => setUploadTitle(e.target.value)}
                placeholder="Chapter 1 Notes"
                className="w-full rounded-lg border border-[#D8C8C0] px-3 py-1.5 text-sm focus:border-[#633D55] focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="matCategory" className="block text-xs font-medium mb-1">
                Category
              </label>
              <select
                id="matCategory"
                value={uploadCategory}
                onChange={(e) => setUploadCategory(e.target.value as MaterialCategory)}
                className="w-full rounded-lg border border-[#D8C8C0] bg-white px-3 py-1.5 text-sm focus:border-[#633D55] focus:outline-none"
              >
                <option value="learning">Learning Material</option>
                <option value="test_reference">Test Reference</option>
              </select>
            </div>

            <div>
              <label htmlFor="matType" className="block text-xs font-medium mb-1">
                Type
              </label>
              <select
                id="matType"
                value={uploadType}
                onChange={(e) => setUploadType(e.target.value as MaterialType)}
                className="w-full rounded-lg border border-[#D8C8C0] bg-white px-3 py-1.5 text-sm focus:border-[#633D55] focus:outline-none"
              >
                <option value="book">Book</option>
                <option value="syllabus">Syllabus</option>
                <option value="class_notes">Class Notes</option>
                <option value="chapter">Chapter</option>
                <option value="study_guide">Study Guide</option>
                <option value="document">Document</option>
                <option value="past_paper">Past Paper</option>
                <option value="sample_paper">Sample Paper</option>
                <option value="exam_pattern">Exam Pattern</option>
                <option value="marking_scheme">Marking Scheme</option>
                <option value="other">Other</option>
              </select>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-end gap-4">
            <Button type="submit" disabled={uploading}>
              {uploading
                ? uploadProgressPct !== null
                  ? `Uploading (${uploadProgressPct}%)...`
                  : "Uploading..."
                : "Upload Material"}
            </Button>
          </div>
        </form>
      </Card>

      {/* Workspace Sub-Navigation Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-[#D8C8C0] pb-2">
        <button
          type="button"
          onClick={() => setActiveTab("materials")}
          className={`rounded-lg px-4 py-1.5 text-sm font-medium cursor-pointer ${
            activeTab === "materials"
              ? "bg-[#633D55] text-white"
              : "text-[#4B3A44] hover:bg-white"
          }`}
        >
          Materials ({materials.length})
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("topics")}
          className={`rounded-lg px-4 py-1.5 text-sm font-medium cursor-pointer ${
            activeTab === "topics"
              ? "bg-[#633D55] text-white"
              : "text-[#4B3A44] hover:bg-white"
          }`}
        >
          Topic &amp; Chapter Tree
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("search")}
          className={`rounded-lg px-4 py-1.5 text-sm font-medium cursor-pointer ${
            activeTab === "search"
              ? "bg-[#633D55] text-white"
              : "text-[#4B3A44] hover:bg-white"
          }`}
        >
          Keyword Search
        </button>
      </div>

      {/* TAB 1: Materials + Page Viewer */}
      {activeTab === "materials" && (
        <div className="space-y-4">
          <div className="flex gap-2">
            {(["all", "learning", "test_reference"] as const).map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setCategoryFilter(cat)}
                className={`rounded-lg px-3 py-1 text-xs font-medium border cursor-pointer ${
                  categoryFilter === cat
                    ? "bg-[#899B86] text-white border-[#899B86]"
                    : "bg-white text-[#4B3A44] border-[#D8C8C0]"
                }`}
              >
                {cat === "all"
                  ? "All"
                  : cat === "learning"
                  ? "Learning Material"
                  : "Test Reference"}
              </button>
            ))}
          </div>

          {loadingContent ? (
            <Card>
              <p className="text-sm text-[#4B3A44]">Loading materials...</p>
            </Card>
          ) : materials.length === 0 ? (
            <Card className="text-center py-8">
              <p className="text-sm text-[#4B3A44]">
                No materials in this workspace yet. Upload a digital PDF or DOCX above.
              </p>
            </Card>
          ) : (
            <div className="space-y-3">
              {materials.map((mat) => (
                <Card key={mat.id} className="space-y-3">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      {renamingId === mat.id ? (
                        <form
                          onSubmit={handleRenameMaterial}
                          className="flex items-center gap-2"
                        >
                          <input
                            type="text"
                            value={renameTitle}
                            onChange={(e) => setRenameTitle(e.target.value)}
                            className="rounded border border-[#633D55] px-2 py-1 text-sm"
                          />
                          <Button type="submit" className="!px-2.5 !py-1 !text-xs">
                            Save
                          </Button>
                          <Button
                            variant="outline"
                            onClick={() => setRenamingId(null)}
                            className="!px-2.5 !py-1 !text-xs"
                          >
                            Cancel
                          </Button>
                        </form>
                      ) : (
                        <h3 className="font-semibold text-[#633D55]">{mat.title}</h3>
                      )}
                      <p className="text-xs text-[#4B3A44] mt-0.5">
                        {mat.original_filename ?? "File"} · {mat.material_type} ·{" "}
                        {mat.page_count !== null ? `${mat.page_count} page(s)` : "Pending"}
                        {mat.file_size_bytes
                          ? ` · ${(mat.file_size_bytes / 1024).toFixed(1)} KB`
                          : ""}
                      </p>
                    </div>
                    <MaterialStatusBadges mat={mat} />
                  </div>

                  {mat.processing_error && (
                    <Alert tone="error" className="!py-2 !text-xs">
                      {mat.processing_error}
                    </Alert>
                  )}

                  {mat.processing_status === "needs_review" && (
                    <Alert tone="info" className="!py-2 !text-xs">
                      {statusDetails[mat.id]?.pages_needs_review
                        ? `${statusDetails[mat.id].pages_needs_review} page(s) need OCR quality review. `
                        : "Some pages need OCR quality review. "}
                      Your file is uploaded and searchable; open <strong>View Pages</strong> to
                      review or correct text manually.
                    </Alert>
                  )}

                  <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-[#F5EFEC]">
                    {(mat.processing_status === "ready" ||
                      mat.processing_status === "needs_review") && (
                      <Button
                        onClick={() => void openPageViewer(mat)}
                        className="!px-3 !py-1.5 !text-xs"
                      >
                        View Pages
                      </Button>
                    )}

                    {(mat.processing_status === "failed" ||
                      mat.processing_status === "needs_review") && (
                      <Button
                        variant="secondary"
                        onClick={() => void handleRetry(mat.id)}
                        className="!px-3 !py-1.5 !text-xs"
                      >
                        Retry Extraction
                      </Button>
                    )}

                    <Button
                      variant="outline"
                      onClick={() => {
                        setRenamingId(mat.id);
                        setRenameTitle(mat.title);
                      }}
                      className="!px-3 !py-1.5 !text-xs"
                    >
                      Rename
                    </Button>

                    <Button
                      variant="outline"
                      onClick={() =>
                        void downloadMaterial(
                          selectedWsId,
                          mat.id,
                          mat.original_filename || `${mat.title}.pdf`
                        ).catch((err) =>
                          setError(err instanceof Error ? err.message : "Download failed.")
                        )
                      }
                      className="!px-3 !py-1.5 !text-xs"
                    >
                      Download
                    </Button>

                    <Button
                      variant="danger"
                      onClick={() => void handleDeleteMaterial(mat.id)}
                      className="!px-3 !py-1.5 !text-xs ml-auto"
                    >
                      Delete
                    </Button>
                  </div>
                </Card>
              ))}
            </div>
          )}

          {/* Page-Level Viewer & Editor */}
          {viewingMaterial && (
            <Card className="border-2 border-[#633D55]/30 space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-lg font-bold text-[#633D55]">
                    Page Viewer &amp; Editor — {viewingMaterial.title}
                  </h3>
                  <p className="text-xs text-[#4B3A44]">
                    Review extracted text or type/fix text for scanned pages.
                    {totalPagesCount > 0 && ` Showing ${pages.length} of ${totalPagesCount} pages.`}
                  </p>
                </div>
                <Button
                  variant="outline"
                  onClick={() => {
                    setViewingMaterial(null);
                    setPages([]);
                    setTotalPagesCount(0);
                    setPagesError(null);
                  }}
                  className="!px-3 !py-1.5 !text-xs"
                >
                  Close Viewer
                </Button>
              </div>

              {pagesError && (
                <Alert tone="error" className="!py-2 !text-xs">
                  {pagesError}
                </Alert>
              )}

              {loadingPages ? (
                <p className="text-sm text-[#4B3A44]">Loading extracted pages...</p>
              ) : pages.length === 0 ? (
                <p className="text-sm text-[#4B3A44]">No extracted pages found.</p>
              ) : (
                <>
                  <div className="flex flex-wrap gap-1.5">
                    {pages.map((p) => (
                      <button
                        key={p.page_number}
                        type="button"
                        onClick={() => selectPage(p)}
                        className={`rounded-lg px-2.5 py-1 text-xs font-medium border cursor-pointer ${
                          activePageNum === p.page_number
                            ? "bg-[#633D55] text-white border-[#633D55]"
                            : p.needs_review
                            ? "bg-amber-50 text-amber-800 border-amber-300"
                            : "bg-white text-[#2A1B24] border-[#D8C8C0]"
                        }`}
                      >
                        Page {p.page_number}
                        {p.needs_review ? " (Needs Entry)" : ""}
                      </button>
                    ))}
                  </div>

                  {getNextPageBatchRange(pages, totalPagesCount, PAGE_BATCH_SIZE) && (
                    <div className="flex items-center gap-3">
                      <Button
                        type="button"
                        variant="outline"
                        disabled={loadingMorePages}
                        onClick={() => void loadMorePages()}
                        className="!px-3 !py-1.5 !text-xs"
                      >
                        {loadingMorePages
                          ? "Loading more pages..."
                          : `Load More Pages (${pages.length} / ${totalPagesCount})`}
                      </Button>
                    </div>
                  )}

                  {activePageObj && (
                    <form onSubmit={handleSavePageCorrection} className="space-y-3">
                      <div className="flex flex-wrap items-center gap-2 text-xs text-[#4B3A44]">
                        <span>Method: {activePageObj.extraction_method}</span>
                        {activePageObj.page_status && (
                          <span className="rounded-full bg-[#D8C8C0]/50 px-2 py-0.5 font-medium text-[#2A1B24]">
                            Status: {activePageObj.page_status}
                          </span>
                        )}
                        {activePageObj.is_corrected && (
                          <span className="rounded-full bg-[#899B86]/25 px-2 py-0.5 text-[#3F5D3C] font-semibold">
                            Learner Corrected
                          </span>
                        )}
                        {activePageObj.needs_review && (
                          <span className="rounded-full bg-amber-100 px-2 py-0.5 text-amber-800 font-semibold">
                            Needs Review / Manual Entry
                          </span>
                        )}
                        {(activePageObj.page_status === "timed_out" ||
                          activePageObj.page_status === "failed" ||
                          activePageObj.page_status === "low_confidence") && (
                          <Button
                            type="button"
                            variant="outline"
                            disabled={retryingPage}
                            onClick={async () => {
                              setRetryingPage(true);
                              setError(null);
                              try {
                                const updated = await retryMaterialPage(
                                  selectedWsId,
                                  viewingMaterial.id,
                                  activePageObj.page_number
                                );
                                setPages((prev) =>
                                  prev.map((p) =>
                                    p.page_number === updated.page_number ? updated : p
                                  )
                                );
                                setEditedText(updated.text);
                                setSuccess(`Retried OCR for page ${updated.page_number}.`);
                                await refreshWorkspaceData(selectedWsId, categoryFilter);
                              } catch (err) {
                                setError(
                                  err instanceof ApiError ? err.message : "Page retry failed."
                                );
                              } finally {
                                setRetryingPage(false);
                              }
                            }}
                            className="!px-2.5 !py-1 !text-xs"
                          >
                            {retryingPage ? "Retrying..." : "Retry Page OCR"}
                          </Button>
                        )}
                      </div>

                      <textarea
                        dir="auto"
                        rows={8}
                        value={editedText}
                        onChange={(e) => setEditedText(e.target.value)}
                        placeholder="Enter or correct text for this page..."
                        className="w-full rounded-xl border border-[#D8C8C0] p-3 text-sm leading-relaxed focus:border-[#633D55] focus:outline-none"
                      />

                      <div className="flex flex-wrap items-center gap-3">
                        <Button type="submit" disabled={savingPage}>
                          {savingPage ? "Saving..." : `Save Page ${activePageNum} Correction`}
                        </Button>
                        <Link
                          href={`/ai-teacher?workspace=${selectedWsId}&material=${viewingMaterial.id}&page=${activePageNum}`}
                          className="inline-flex items-center rounded-lg border border-[#633D55] px-3 py-2 text-xs font-medium text-[#633D55] hover:bg-[#633D55]/10"
                        >
                          Explain This Page
                        </Link>
                      </div>
                    </form>
                  )}
                </>
              )}
            </Card>
          )}
        </div>
      )}

      {/* TAB 2: Topic & Chapter Tree */}
      {activeTab === "topics" && (
        <div className="space-y-4">
          <Card>
            <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
              <div>
                <h2 className="text-base font-semibold text-[#633D55]">
                  Detected Topics &amp; Chapters
                </h2>
                <p className="text-xs text-[#4B3A44]">
                  Review rule-detected headings, add missing topics, or confirm the structure.
                </p>
              </div>
              {topics.length > 0 && (
                <Button variant="secondary" onClick={() => void handleConfirmAllTopics()}>
                  Confirm All Topics
                </Button>
              )}
            </div>

            {topics.length === 0 ? (
              <p className="text-sm text-[#4B3A44]">
                No topics detected yet. Upload a structured PDF/DOCX or add a topic below.
              </p>
            ) : (
              <div className="space-y-2">{topics.map((t) => renderTopicNode(t))}</div>
            )}
          </Card>

          <Card>
            <h3 className="text-sm font-semibold text-[#633D55] mb-3">
              Add Topic Manually
            </h3>
            <form onSubmit={handleCreateTopic} className="grid grid-cols-1 sm:grid-cols-4 gap-3">
              <input
                type="text"
                required
                value={newTopicTitle}
                onChange={(e) => setNewTopicTitle(e.target.value)}
                placeholder="Topic title"
                className="rounded-lg border border-[#D8C8C0] px-3 py-1.5 text-sm sm:col-span-2 focus:border-[#633D55] focus:outline-none"
              />
              <select
                value={newTopicType}
                onChange={(e) => setNewTopicType(e.target.value as TopicType)}
                className="rounded-lg border border-[#D8C8C0] bg-white px-3 py-1.5 text-sm focus:border-[#633D55] focus:outline-none"
              >
                <option value="chapter">Chapter</option>
                <option value="topic">Topic</option>
                <option value="subtopic">Subtopic</option>
                <option value="unit">Unit</option>
                <option value="concept">Concept</option>
              </select>
              <select
                value={newTopicParentId}
                onChange={(e) => setNewTopicParentId(e.target.value)}
                className="rounded-lg border border-[#D8C8C0] bg-white px-3 py-1.5 text-sm focus:border-[#633D55] focus:outline-none"
              >
                <option value="">Top-level (no parent)</option>
                {topics.map((t) => (
                  <option key={t.id} value={t.id}>
                    Under: {t.title}
                  </option>
                ))}
              </select>
              <div className="sm:col-span-4">
                <Button type="submit">Add Topic</Button>
              </div>
            </form>
          </Card>
        </div>
      )}

      {/* TAB 3: Keyword Search */}
      {activeTab === "search" && (
        <div className="space-y-4">
          <Card>
            <form onSubmit={handleSearch} className="flex flex-wrap gap-3">
              <input
                type="search"
                required
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search keywords across your uploaded materials..."
                className="flex-1 min-w-[220px] rounded-lg border border-[#D8C8C0] px-3 py-2 text-sm focus:border-[#633D55] focus:outline-none"
              />
              <select
                value={searchMaterialId}
                onChange={(e) => setSearchMaterialId(e.target.value)}
                className="rounded-lg border border-[#D8C8C0] bg-white px-3 py-2 text-sm focus:border-[#633D55] focus:outline-none"
              >
                <option value="">All materials in workspace</option>
                {materials.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.title}
                  </option>
                ))}
              </select>
              <Button type="submit" disabled={searching}>
                {searching ? "Searching..." : "Search"}
              </Button>
            </form>
          </Card>

          {searchResults !== null && (
            <Card>
              <h3 className="text-sm font-semibold text-[#633D55] mb-3">
                Search Results ({searchResults.length})
              </h3>
              {searchResults.length === 0 ? (
                <p className="text-sm text-[#4B3A44]">
                  No matching passages found in this workspace.
                </p>
              ) : (
                <div className="space-y-3">
                  {searchResults.map((hit) => (
                    <div
                      key={hit.chunk_id}
                      className="rounded-xl border border-[#D8C8C0] bg-[#FAF7F5] p-3.5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[#633D55] font-semibold">
                        <span>
                          {hit.material_title}
                          {hit.heading_path ? ` › ${hit.heading_path}` : ""}
                        </span>
                        <span>Page {hit.page_start}</span>
                      </div>
                      <p dir="auto" className="mt-1.5 text-sm text-[#2A1B24] leading-relaxed">
                        {renderHighlightedSnippet(hit.snippet)}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
