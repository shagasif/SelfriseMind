import { apiRequest, clearAccessToken, setAccessToken } from "@/services/api";
import type {
  AuthMeResponse,
  ConsentItem,
  ProfileResponse,
  ProfileUpdateRequest,
  TokenResponse,
} from "@/types/api";

export async function registerUser(payload: {
  email: string;
  password: string;
  display_name: string;
}): Promise<TokenResponse> {
  const data = await apiRequest<TokenResponse>("/api/v1/auth/register", {
    method: "POST",
    auth: false,
    body: JSON.stringify(payload),
  });
  setAccessToken(data.access_token);
  return data;
}

export async function loginUser(payload: {
  email: string;
  password: string;
}): Promise<TokenResponse> {
  const data = await apiRequest<TokenResponse>("/api/v1/auth/login", {
    method: "POST",
    auth: false,
    body: JSON.stringify(payload),
  });
  setAccessToken(data.access_token);
  return data;
}

export function logoutUser(): void {
  clearAccessToken();
}

export async function fetchAuthMe(): Promise<AuthMeResponse> {
  return apiRequest<AuthMeResponse>("/api/v1/auth/me");
}

export async function submitConsents(
  consents: ConsentItem[]
): Promise<{ recorded: number }> {
  return apiRequest<{ recorded: number }>("/api/v1/auth/consents", {
    method: "POST",
    body: JSON.stringify({ consents }),
  });
}

export async function fetchProfile(): Promise<ProfileResponse> {
  return apiRequest<ProfileResponse>("/api/v1/profile");
}

export async function updateProfile(
  payload: ProfileUpdateRequest
): Promise<ProfileResponse> {
  return apiRequest<ProfileResponse>("/api/v1/profile", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}
