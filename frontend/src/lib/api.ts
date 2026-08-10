export type HealthResponse = {
  status: "ok";
  application: string;
  version: string;
  environment: string;
  database: string;
  timestamp: string;
};

const API_BASE = import.meta.env.VITE_AEGIS_API_URL ?? "http://127.0.0.1:8765/api/v1";

export async function getHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const response = await fetch(`${API_BASE}/health`, { signal });
  if (!response.ok) {
    throw new Error(`Backend health check failed (${response.status})`);
  }
  return response.json() as Promise<HealthResponse>;
}
