import { apiRequest } from "@/services/api";
import type {
  SubjectListResponse,
  WorkspaceCreateRequest,
  WorkspaceListResponse,
  WorkspaceResponse,
  WorkspaceSettingsResponse,
  WorkspaceSettingsUpdateRequest,
  WorkspaceUpdateRequest,
} from "@/types/api";

export async function listSubjects(params?: {
  featured?: boolean;
  q?: string;
}): Promise<SubjectListResponse> {
  const query = new URLSearchParams();
  if (params?.featured !== undefined) {
    query.set("featured", String(params.featured));
  }
  if (params?.q?.trim()) {
    query.set("q", params.q.trim());
  }
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return apiRequest<SubjectListResponse>(`/api/v1/subjects${suffix}`);
}

export async function listWorkspaces(
  status: "active" | "archived" | "all" = "active"
): Promise<WorkspaceListResponse> {
  return apiRequest<WorkspaceListResponse>(`/api/v1/workspaces?status=${status}`);
}

export async function createWorkspace(
  payload: WorkspaceCreateRequest
): Promise<WorkspaceResponse> {
  return apiRequest<WorkspaceResponse>("/api/v1/workspaces", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getWorkspace(workspaceId: string): Promise<WorkspaceResponse> {
  return apiRequest<WorkspaceResponse>(`/api/v1/workspaces/${workspaceId}`);
}

export async function updateWorkspace(
  workspaceId: string,
  payload: WorkspaceUpdateRequest
): Promise<WorkspaceResponse> {
  return apiRequest<WorkspaceResponse>(`/api/v1/workspaces/${workspaceId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function deleteWorkspace(workspaceId: string): Promise<void> {
  await apiRequest<void>(`/api/v1/workspaces/${workspaceId}`, {
    method: "DELETE",
  });
}

export async function restoreWorkspace(
  workspaceId: string
): Promise<WorkspaceResponse> {
  return apiRequest<WorkspaceResponse>(`/api/v1/workspaces/${workspaceId}/restore`, {
    method: "POST",
  });
}

export async function getWorkspaceSettings(
  workspaceId: string
): Promise<WorkspaceSettingsResponse> {
  return apiRequest<WorkspaceSettingsResponse>(
    `/api/v1/workspaces/${workspaceId}/settings`
  );
}

export async function updateWorkspaceSettings(
  workspaceId: string,
  payload: WorkspaceSettingsUpdateRequest
): Promise<WorkspaceSettingsResponse> {
  return apiRequest<WorkspaceSettingsResponse>(
    `/api/v1/workspaces/${workspaceId}/settings`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    }
  );
}

export async function confirmWorkspaceSubject(
  workspaceId: string,
  payload: { subject_id?: string; new_subject_name?: string }
): Promise<WorkspaceResponse> {
  return apiRequest<WorkspaceResponse>(
    `/api/v1/workspaces/${workspaceId}/subject/confirm`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}
