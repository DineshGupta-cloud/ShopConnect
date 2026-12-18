import axios from "axios";

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1",
  headers: { "Content-Type": "application/json" },
});

export function authHeaders(accessToken: string) {
  return { Authorization: `Bearer ${accessToken}` };
}

export function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const data = error.response?.data as { code?: string; detail?: string } | undefined;
    return data?.code || data?.detail || "Something went wrong. Please try again.";
  }
  return "Something went wrong. Please try again.";
}
