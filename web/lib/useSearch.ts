"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { checkSources, lookForChanges, moreListings, searchListings, understand } from "./api";
import {
  type Filters,
  type FirstReply,
  type Listing,
  NO_FILTERS,
  type SearchReply,
  type Section,
  START_FILTERS,
  type Understood,
} from "./types";

const POLL_EVERY_MS = 60_000;
const MOST_CHECKED = 100;
const POLL_FOR_MS = 10 * 60_000;

/** With no filters in the address the page opens on internships and fresher jobs. */
function readAddress(): Filters {
  try {
    const saved = new URLSearchParams(window.location.search).get("filters");
    return saved ? { ...NO_FILTERS, ...JSON.parse(saved) } : START_FILTERS;
  } catch {
    return START_FILTERS;
  }
}

/** A search sent before the scripts had loaded arrives in the address as plain text. */
const readRequest = () => new URLSearchParams(window.location.search).get("q")?.slice(0, 300) ?? "";

function writeAddress(filters: Filters) {
  // The device position stays out of the address, so a shared link never gives it away.
  const changed = Object.entries(filters).filter(
    ([name, value]) =>
      name !== "lat" &&
      name !== "lon" &&
      JSON.stringify(value) !== JSON.stringify(NO_FILTERS[name as keyof Filters]),
  );
  const written = JSON.stringify(Object.fromEntries(changed));
  const query = written === '{"level":"fresher"}' ? "/" : `?filters=${encodeURIComponent(written)}`;
  window.history.replaceState(null, "", query);
}

/** `first` holds the newest openings that came with the page, if there are any. */
export function useSearch(first: FirstReply | null) {
  const [filters, setFilters] = useState<Filters>(START_FILTERS);
  const [reply, setReply] = useState<SearchReply | null>(first);
  const [unstated, setUnstated] = useState<Listing[]>(first?.unstated ?? []);
  const [understood, setUnderstood] = useState<Understood | null>(null);
  const [settled, setSettled] = useState(0);
  const [isLoading, setIsLoading] = useState(!first);
  const [error, setError] = useState("");
  const [fresh, setFresh] = useState(0);
  const [firstRequest, setFirstRequest] = useState("");
  const running = useRef<AbortController | null>(null);
  const retry = useRef<() => Promise<void>>(async () => undefined);

  const run = useCallback(async (next: Filters) => {
    running.current?.abort();
    const controller = new AbortController();
    running.current = controller;
    retry.current = () => run(next);
    setFilters(next);
    writeAddress(next);
    setIsLoading(true);
    setError("");
    setFresh(0);
    try {
      const found = await searchListings(next, controller.signal);
      const extra = found.totals.unstated
        ? await moreListings(next, "unstated", 0, found.upto)
        : { items: [] };
      if (controller.signal.aborted) return;
      setReply(found);
      setUnstated(extra.items);
    } catch (problem) {
      if (controller.signal.aborted) return;
      setError(problem instanceof Error ? problem.message : "The search failed. Please try again.");
    }
    setIsLoading(false);
  }, []);

  const askFrom = useCallback(
    async (text: string, current: Filters) => {
      if (!text.trim()) return run(NO_FILTERS);
      running.current?.abort();
      const controller = new AbortController();
      running.current = controller;
      retry.current = () => askFrom(text, current);
      setIsLoading(true);
      setError("");
      try {
        const next = await understand(text, current);
        // Someone who asks again quickly wants only the last answer.
        if (controller.signal.aborted) return;
        setUnderstood(next);
        setSettled((times) => times + 1);
        await run(next.filters);
      } catch (problem) {
        if (controller.signal.aborted) return;
        setIsLoading(false);
        setError(
          problem instanceof Error ? problem.message : "That could not be read. Use the filters instead.",
        );
      }
    },
    [run],
  );

  useEffect(() => {
    const request = readRequest();
    setFirstRequest(request);
    if (request) void askFrom(request, NO_FILTERS);
    // Going back restores the start page as it came, while the address holds a later search.
    else if (!first || window.location.search) void run(readAddress());
    return () => running.current?.abort();
  }, [run, askFrom, first]);

  // The newest value, read by the timer below without restarting it.
  const shown = useRef<number[]>([]);
  shown.current = [...(reply?.items ?? []), ...unstated].slice(0, MOST_CHECKED).map(({ id }) => id);

  const latestUnstated = useRef(unstated);
  latestUnstated.current = unstated;

  const removeClosed = useCallback((closed: Set<number>) => {
    const isOpen = ({ id }: Listing) => !closed.has(id);
    const goneBelow = latestUnstated.current.filter((listing) => closed.has(listing.id)).length;
    setUnstated((items) => items.filter(isOpen));
    setReply((current) => {
      if (!current) return current;
      const items = current.items.filter(isOpen);
      const confirmed = current.totals.confirmed - (current.items.length - items.length);
      return { ...current, items, totals: { confirmed, unstated: current.totals.unstated - goneBelow } };
    });
  }, []);

  const upto = reply?.upto;
  useEffect(() => {
    if (!upto) return;
    let isCurrent = true;
    const look = async () => {
      if (document.visibilityState !== "visible") return;
      const { total, closed } = await lookForChanges(filters, upto, shown.current);
      if (!isCurrent) return;
      setFresh(total);
      if (closed.length) removeClosed(new Set(closed));
    };
    const ignore = () => undefined; // The saved results stay on screen; the next look tries again.
    // Openings that came with the page may be some minutes old.
    if (upto === first?.upto) look().catch(ignore);
    checkSources(filters)
      .then(({ checked }) => (checked ? look() : undefined))
      .catch(ignore);
    const timer = setInterval(() => look().catch(ignore), POLL_EVERY_MS);
    const end = setTimeout(() => clearInterval(timer), POLL_FOR_MS);
    return () => {
      isCurrent = false;
      clearInterval(timer);
      clearTimeout(end);
    };
  }, [filters, upto, first, removeClosed]);

  // The newest filters, because an answer such as the device position can arrive much later.
  const latest = useRef(filters);
  latest.current = filters;
  function change(part: Partial<Filters>) {
    setUnderstood(null);
    return run({ ...latest.current, ...part });
  }

  async function loadMore(section: Section) {
    if (!reply) return;
    const search = running.current;
    const shown = section === "confirmed" ? reply.items : unstated;
    try {
      const { items } = await moreListings(filters, section, shown.length, reply.upto);
      // Another search has started since, so these belong to nothing on the screen.
      if (search !== running.current) return;
      if (section === "confirmed")
        setReply((current) => current && { ...current, items: [...current.items, ...items] });
      else setUnstated((current) => [...current, ...items]);
    } catch (problem) {
      if (search !== running.current) return;
      retry.current = () => loadMore(section);
      setError(problem instanceof Error ? problem.message : "More openings could not be loaded.");
    }
  }

  return {
    filters,
    reply,
    unstated,
    understood,
    settled,
    isLoading,
    error,
    fresh,
    firstRequest,
    ask: (text: string) => askFrom(text, filters),
    change,
    loadMore,
    showFresh: () => run(filters),
    tryAgain: () => {
      setError("");
      return retry.current();
    },
    clear: () => {
      setUnderstood(null);
      return run(NO_FILTERS);
    },
  };
}
