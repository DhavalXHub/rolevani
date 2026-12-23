import type { Filters, Listing, ListingDetail, SearchReply, Section, Understood } from "./types";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

const OFFLINE = "Could not reach Rolevani. Check your connection and try again.";

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api/py${path}`, init);
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError(OFFLINE, 0);
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(
      body?.detail ?? "Something went wrong on our side. Please try again.",
      response.status,
    );
  }
  return body as T;
}

export function send<T>(path: string, data: unknown, method = "POST"): Promise<T> {
  return api<T>(path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}

/** Ask with these filters. The device position goes in a header, because hosts write addresses to their logs. */
function ask<T>(
  path: string,
  { lat, lon, ...filters }: Filters,
  more: Record<string, string | number> = {},
  init: RequestInit = {},
) {
  const values = Object.entries(more).map(([name, value]) => [name, String(value)]);
  const query = new URLSearchParams([["filters", JSON.stringify(filters)], ...values]);
  const headers: HeadersInit = lat === null || lon === null ? {} : { "X-Position": `${lat},${lon}` };
  return api<T>(`${path}?${query}`, { ...init, headers });
}

export const understand = (text: string, previous: Filters | null) =>
  send<Understood>("/understand", { text, previous });

export const searchListings = (filters: Filters, signal?: AbortSignal) =>
  ask<SearchReply>("/listings", filters, {}, { signal });

export const moreListings = (filters: Filters, section: Section, offset: number, upto: number) =>
  ask<{ items: Listing[] }>("/listings", filters, { section, offset, upto });

export const lookForChanges = (filters: Filters, after: number, shown: number[]) =>
  ask<{ total: number; closed: number[] }>("/listings/new", filters, { after, shown: shown.join(",") });

export const getListing = (id: number) => api<ListingDetail>(`/listings/${id}`);

export const checkSources = (filters: Filters) =>
  send<{ checked: number; failed: number; slow: number }>("/listings/check", filters);

export const listTopics = () =>
  api<{ id: string; label: string }[]>("/topics").then((topics) =>
    topics.map(({ id, label }) => ({ value: id, label })),
  );
