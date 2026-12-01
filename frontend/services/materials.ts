import { API_BASE_URL, ApiError, apiRequest, getAccessToken } from "@/services/api";
import type {
  DocumentPageListResponse,
  DocumentPageResponse,
  JobSummary,
  MaterialCategory,
  MaterialListResponse,
  MaterialResponse,
  MaterialStatusResponse,
  MaterialType,
  MaterialUpdateRequest,
  MaterialUploadResponse,
  SearchResponse,
  TopicCreateRequest,
  TopicNodeResponse,
  TopicTreeResponse,
  TopicUpdateRequest,
  UploadChunkResponse,
  UploadSessionResponse,
} from "@/types/api";

export async function uploadMaterial(
  workspaceId: string,
  payload: {
    file: File;
    title: string;
    material_category: MaterialCategory;
    material_type: MaterialType;
    copyright_attested?: boolean;
  }
): Promise<MaterialUploadResponse> {
  const formData = new FormData();
  formData.append("file", payload.file);
  formData.append("title", payload.title);
  formData.append("material_category", payload.material_category);
  formData.append("material_type", payload.material_type);
  if (payload.copyright_attested) {
    formData.append("copyright_attested", "true");
  }

  return apiRequest<MaterialUploadResponse>(
    `/api/v1/workspaces/${workspaceId}/materials/upload`,
    {
      method: "POST",
      body: formData,
    }
  );
}

const CHUNKED_THRESHOLD_BYTES = 5 * 1024 * 1024;

export async function uploadMaterialSmart(
  workspaceId: string,
  payload: {
    file: File;
    title: string;
    material_category: MaterialCategory;
    material_type: MaterialType;
    copyright_attested?: boolean;
  },
  onProgress?: (pct: number) => void
): Promise<MaterialUploadResponse> {
  if (payload.file.size <= CHUNKED_THRESHOLD_BYTES) {
    onProgress?.(20);
    const res = await uploadMaterial(workspaceId, payload);
    onProgress?.(100);
    return res;
  }

  const session = await apiRequest<UploadSessionResponse>(
    `/api/v1/workspaces/${workspaceId}/materials/upload-sessions`,
    {
      method: "POST",
      body: JSON.stringify({
        title: payload.title,
        material_category: payload.material_category,
        material_type: payload.material_type,
        original_filename: payload.file.name,
        total_size_bytes: payload.file.size,
        copyright_attested: Boolean(payload.copyright_attested),
      }),
    }
  );

  const token = getAccessToken();
  const received = new Set(session.received_chunks);
  for (let i = 0; i < session.total_chunks; i++) {
    if (!received.has(i)) {
      const start = i * session.chunk_size_bytes;
      const end = Math.min(payload.file.size, start + session.chunk_size_bytes);
      const slice = payload.file.slice(start, end);
      const headers = new Headers();
      if (token) headers.set("Authorization", `Bearer ${token}`);

      const res = await fetch(
        `${API_BASE_URL}/api/v1/workspaces/${workspaceId}/materials/upload-sessions/${session.id}/chunks/${i}`,
        { method: "PUT", headers, body: slice }
      );
      if (!res.ok) {
        throw new ApiError(res.status, "CHUNK_UPLOAD_FAILED", `Failed uploading chunk ${i + 1}.`);
      }
      const chunkRes = (await res.json()) as UploadChunkResponse;
      chunkRes.received_chunks.forEach((c) => received.add(c));
    }
    onProgress?.(Math.min(95, Math.round(((i + 1) / session.total_chunks) * 95)));
  }

  const completed = await apiRequest<MaterialUploadResponse>(
    `/api/v1/workspaces/${workspaceId}/materials/upload-sessions/${session.id}/complete`,
    { method: "POST" }
  );
  onProgress?.(100);
  return completed;
}

export async function retryMaterialPage(
  workspaceId: string,
  materialId: string,
  pageNumber: number
): Promise<DocumentPageResponse> {
  return apiRequest<DocumentPageResponse>(
    `/api/v1/workspaces/${workspaceId}/materials/${materialId}/pages/${pageNumber}/retry`,
    { method: "POST" }
  );
}

export async function listMaterials(
  workspaceId: string,
  category?: MaterialCategory
): Promise<MaterialListResponse> {
  const suffix = category ? `?category=${category}` : "";
  return apiRequest<MaterialListResponse>(
    `/api/v1/workspaces/${workspaceId}/materials${suffix}`
  );
}

export async function updateMaterial(
  workspaceId: string,
  materialId: string,
  payload: MaterialUpdateRequest
): Promise<MaterialResponse> {
  return apiRequest<MaterialResponse>(
    `/api/v1/workspaces/${workspaceId}/materials/${materialId}`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    }
  );
}

export async function deleteMaterial(
  workspaceId: string,
  materialId: string
): Promise<void> {
  await apiRequest<void>(
    `/api/v1/workspaces/${workspaceId}/materials/${materialId}`,
    {
      method: "DELETE",
    }
  );
}

export async function downloadMaterial(
  workspaceId: string,
  materialId: string,
  filename: string
): Promise<void> {
  const token = getAccessToken();
  const headers = new Headers();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(
    `${API_BASE_URL}/api/v1/workspaces/${workspaceId}/materials/${materialId}/download`,
    { headers }
  );
  if (!response.ok) {
    throw new ApiError(
      response.status,
      "DOWNLOAD_FAILED",
      `Download failed with status ${response.status}`
    );
  }

  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export async function getMaterialStatus(
  workspaceId: string,
  materialId: string
): Promise<MaterialStatusResponse> {
  return apiRequest<MaterialStatusResponse>(
    `/api/v1/workspaces/${workspaceId}/materials/${materialId}/status`
  );
}

export async function retryMaterial(
  workspaceId: string,
  materialId: string
): Promise<MaterialUploadResponse> {
  return apiRequest<MaterialUploadResponse>(
    `/api/v1/workspaces/${workspaceId}/materials/${materialId}/retry`,
    { method: "POST" }
  );
}

export async function listMaterialPages(
  workspaceId: string,
  materialId: string,
  fromPage = 1,
  toPage = 20
): Promise<DocumentPageListResponse> {
  return apiRequest<DocumentPageListResponse>(
    `/api/v1/workspaces/${workspaceId}/materials/${materialId}/pages?from_page=${fromPage}&to_page=${toPage}`
  );
}

export async function correctMaterialPage(
  workspaceId: string,
  materialId: string,
  pageNumber: number,
  correctedText: string
): Promise<DocumentPageResponse> {
  return apiRequest<DocumentPageResponse>(
    `/api/v1/workspaces/${workspaceId}/materials/${materialId}/pages/${pageNumber}`,
    {
      method: "PATCH",
      body: JSON.stringify({ corrected_text: correctedText }),
    }
  );
}

export async function getTopicTree(workspaceId: string): Promise<TopicTreeResponse> {
  return apiRequest<TopicTreeResponse>(`/api/v1/workspaces/${workspaceId}/topics`);
}

export async function createTopic(
  workspaceId: string,
  payload: TopicCreateRequest
): Promise<TopicNodeResponse> {
  return apiRequest<TopicNodeResponse>(`/api/v1/workspaces/${workspaceId}/topics`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateTopic(
  workspaceId: string,
  topicId: string,
  payload: TopicUpdateRequest
): Promise<TopicNodeResponse> {
  return apiRequest<TopicNodeResponse>(
    `/api/v1/workspaces/${workspaceId}/topics/${topicId}`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    }
  );
}

export async function deleteTopic(
  workspaceId: string,
  topicId: string
): Promise<void> {
  await apiRequest<void>(`/api/v1/workspaces/${workspaceId}/topics/${topicId}`, {
    method: "DELETE",
  });
}

export async function confirmTopics(
  workspaceId: string,
  payload: { topic_ids?: string[]; confirm_all?: boolean }
): Promise<{ confirmed: number }> {
  return apiRequest<{ confirmed: number }>(
    `/api/v1/workspaces/${workspaceId}/topics/confirm`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function searchMaterials(
  workspaceId: string,
  q: string,
  materialId?: string
): Promise<SearchResponse> {
  const params = new URLSearchParams({ q });
  if (materialId) params.set("material_id", materialId);
  return apiRequest<SearchResponse>(
    `/api/v1/workspaces/${workspaceId}/search?${params.toString()}`
  );
}

export async function getJobStatus(jobId: string): Promise<JobSummary> {
  return apiRequest<JobSummary>(`/api/v1/jobs/${jobId}`);
}
