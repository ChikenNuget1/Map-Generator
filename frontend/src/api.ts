import type { City, HeritageData, Meta, WorldListItem, WorldPayload } from "./types";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail || detail;
    } catch {
      /* not JSON */
    }
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return res.json() as Promise<T>;
}

export const api = {
  meta: () => request<Meta>("/api/meta"),
  list: () => request<WorldListItem[]>("/api/worlds"),
  create: (config: Record<string, unknown>) =>
    request<{ id: string; name: string; seed: number }>("/api/worlds", { method: "POST", body: JSON.stringify({ config }) }),
  load: (id: string) => request<WorldPayload>(`/api/worlds/${id}`),
  city: (id: string, sid: number) => request<City>(`/api/worlds/${id}/cities/${sid}`),
  heritage: (id: string, cid: number) => request<HeritageData>(`/api/worlds/${id}/cultures/${cid}/heritage`),
  remove: (id: string) => request<{ deleted: string }>(`/api/worlds/${id}`, { method: "DELETE" }),
  regenerate: (id: string, stage: string) =>
    request<{ regenerated: string[] }>(`/api/worlds/${id}/regenerate`, { method: "POST", body: JSON.stringify({ stage }) }),
  edit: (id: string, kind: string, eid: number, data: { name?: string; notes?: string }) =>
    request(`/api/worlds/${id}/entities/${kind}/${eid}`, { method: "PATCH", body: JSON.stringify(data) }),
  lore: (id: string, kind: string, eid: number) =>
    request<{ available: boolean; cached: LoreResult | null }>(`/api/worlds/${id}/lore/${kind}/${eid}`),
  makeLore: (id: string, kind: string, eid: number) =>
    request<LoreResult>(`/api/worlds/${id}/lore/${kind}/${eid}`, { method: "POST" }),
};

export interface LoreResult {
  text: string;
  model: string | null;
  report: { ok: boolean; unknown_entities: string[]; unsupported_numbers: number[]; unrecognised_names: string[] };
}
