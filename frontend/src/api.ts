import type { AnalysisResult, ChangesResponse, CharactersResponse, SampleAccount, StockDetail } from "./types";

const BASE = import.meta.env.VITE_API_BASE ?? "";

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, init);
  if (!res.ok) {
    let msg = `요청에 실패했어요 (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) msg = String(body.detail);
    } catch {
      /* 본문 없음 */
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  samples: () => call<SampleAccount[]>("/api/samples"),
  characters: () => call<CharactersResponse>("/api/characters"),
  stock: (code: string) => call<StockDetail>(`/api/stocks/${encodeURIComponent(code)}`),
  changes: (key: string) => call<ChangesResponse>(`/api/characters/${encodeURIComponent(key)}/changes`),
  analysis: (id: string, signal?: AbortSignal) =>
    call<{ id: string; result: AnalysisResult }>(`/api/analyses/${encodeURIComponent(id)}`, { signal }),
  upload: (file: File, signal?: AbortSignal) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("broker", "직접 연결");
    fd.append("label", file.name.replace(/\.xlsx?$/i, ""));
    return call<{ id: string; result: AnalysisResult }>("/api/analyze", { method: "POST", body: fd, signal });
  },
};
