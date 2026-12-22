// Every call to the backend goes through this file.

export interface Church {
  id: string;
  name: string;
  location: string | null;
}

export interface Service {
  id: string;
  church_id: string;
  name: string;
  starts_at: string;
}

export interface Health {
  status: "ok" | "error";
  version: string;
  database: { connected: boolean; up_to_date: boolean; revision: string | null };
}

async function request<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method: body ? "POST" : "GET",
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  }).catch(() => null);

  if (response?.ok) return response.json();

  const problem = await response?.json().catch(() => null);
  if (typeof problem?.detail === "string") throw new Error(problem.detail);
  throw new Error(
    problem ? "SautiNexa could not accept those details." : "The SautiNexa backend did not answer.",
  );
}

/** Returns null when the backend cannot be reached. */
export async function getHealth(): Promise<Health | null> {
  try {
    const response = await fetch("/api/health");
    // The backend sends 503 with the same details when its database has a problem.
    return response.ok || response.status === 503 ? await response.json() : null;
  } catch {
    return null;
  }
}

export const listChurches = () => request<Church[]>("/churches");

export const createChurch = (name: string, location: string) =>
  request<Church>("/churches", { name, location: location.trim() || null });

export const listServices = (churchId: string) =>
  request<Service[]>(`/churches/${churchId}/services`);

export const createService = (churchId: string, name: string, startsAt: Date) =>
  request<Service>(`/churches/${churchId}/services`, { name, starts_at: startsAt.toISOString() });
