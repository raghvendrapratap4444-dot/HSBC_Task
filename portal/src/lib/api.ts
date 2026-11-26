import type {
  CompareResponse,
  EstimateRecord,
  HousingProperty,
  MarketStats,
  PropertyFeatures,
  PropertyFilterParams,
  WhatIfResponse,
} from "./types";

/**
 * Browser calls use NEXT_PUBLIC_* (host-reachable URLs like localhost).
 * Server components inside Docker must use internal service hostnames
 * (PYTHON_API_URL / JAVA_API_URL), otherwise "localhost" points at the
 * portal container and SSR fetches fail with "fetch failed".
 */
function pythonApiBase(): string {
  if (typeof window === "undefined") {
    return (
      process.env.PYTHON_API_URL ??
      process.env.NEXT_PUBLIC_PYTHON_API_URL ??
      "http://localhost:8001"
    );
  }
  return process.env.NEXT_PUBLIC_PYTHON_API_URL ?? "http://localhost:8001";
}

function javaApiBase(): string {
  if (typeof window === "undefined") {
    return (
      process.env.JAVA_API_URL ??
      process.env.NEXT_PUBLIC_JAVA_API_URL ??
      "http://localhost:8080"
    );
  }
  return process.env.NEXT_PUBLIC_JAVA_API_URL ?? "http://localhost:8080";
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });

  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Request failed (${response.status})`);
  }

  return response.json() as Promise<T>;
}

function toQuery(params: PropertyFilterParams): string {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      search.set(key, String(value));
    }
  });
  const qs = search.toString();
  return qs ? `?${qs}` : "";
}

export async function createEstimate(payload: PropertyFeatures) {
  return request<{ estimate: EstimateRecord; history: EstimateRecord[] }>(
    `${pythonApiBase()}/estimate`,
    { method: "POST", body: JSON.stringify(payload) },
  );
}

export async function fetchHistory() {
  return request<EstimateRecord[]>(`${pythonApiBase()}/history`);
}

export async function clearHistory() {
  return request<{ cleared: boolean }>(`${pythonApiBase()}/history`, { method: "DELETE" });
}

export async function compareProperties(properties: PropertyFeatures[]) {
  return request<CompareResponse>(`${pythonApiBase()}/compare`, {
    method: "POST",
    body: JSON.stringify({ properties }),
  });
}

export async function fetchMarketStats() {
  return request<MarketStats>(`${javaApiBase()}/api/stats`);
}

export async function fetchProperties(params: PropertyFilterParams = {}) {
  return request<HousingProperty[]>(`${javaApiBase()}/api/properties${toQuery(params)}`);
}

export async function fetchSegmentStats(params: PropertyFilterParams = {}) {
  return request<MarketStats>(`${javaApiBase()}/api/segment-stats${toQuery(params)}`);
}

export async function runWhatIf(payload: Record<string, number>) {
  return request<WhatIfResponse>(`${javaApiBase()}/api/what-if`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function exportUrl(format: "csv" | "pdf", params: PropertyFilterParams = {}) {
  return `${javaApiBase()}/api/export/${format}${toQuery(params)}`;
}

export function formatCurrency(value: number) {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(value);
}
