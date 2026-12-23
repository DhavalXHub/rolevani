"use client";

import { Button } from "@astryxdesign/core/Button";
import { Skeleton } from "@astryxdesign/core/Skeleton";
import { ExternalLink, X } from "lucide-react";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { getListing } from "@/lib/api";
import {
  APPLY_LABELS,
  applyMethod,
  formatAge,
  formatDate,
  formatDuration,
  formatLevel,
  formatMonth,
  formatPay,
  formatPlace,
  formatWorkplace,
  NOT_STATED,
  SOURCE_NAMES,
} from "@/lib/format";
import type { Listing, ListingDetail } from "@/lib/types";
import styles from "./DetailPanel.module.css";
import { MatchReasons } from "./MatchReasons";
import { SaveButton } from "./SaveButton";

/** On narrow screens the panel covers the list, so Tab must not reach what is behind it. */
const COVERS_PAGE = "(max-width: 1023px)";

function keepFocusIn(panel: HTMLElement, event: KeyboardEvent) {
  const stops = [...panel.querySelectorAll<HTMLElement>("a[href], button:not(:disabled)")];
  const edge = event.shiftKey ? stops[0] : stops.at(-1);
  const isOutside = !panel.contains(document.activeElement);
  if (!isOutside && document.activeElement !== edge && document.activeElement !== panel) return;
  if (document.activeElement === panel && !event.shiftKey) return;
  event.preventDefault();
  (event.shiftKey ? stops.at(-1) : stops[0])?.focus();
}

type Props = {
  id: number;
  /** The row that was pressed, shown until the full text arrives. */
  known?: Listing;
  onClose: () => void;
};

export function DetailPanel({ id, known, onClose }: Props) {
  const [listing, setListing] = useState<ListingDetail | null>(null);
  const [error, setError] = useState("");
  const panel = useRef<HTMLElement>(null);

  useEffect(() => {
    let isCurrent = true;
    getListing(id).then(
      (found) => isCurrent && setListing(found),
      (problem) => isCurrent && setError(problem.message),
    );
    return () => {
      isCurrent = false;
    };
  }, [id]);

  // A layout effect, because the panel must still be on the page when the focus moves back to the list.
  useLayoutEffect(() => {
    const opened = panel.current;
    opened?.focus();
    return () => {
      if (opened?.contains(document.activeElement))
        document.querySelector<HTMLElement>(`[data-listing="${id}"]`)?.focus();
    };
  }, [id]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
      if (event.key === "Tab" && panel.current && window.matchMedia(COVERS_PAGE).matches)
        keepFocusIn(panel.current, event);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <aside
      ref={panel}
      className={styles.panel}
      aria-label="Opening details"
      aria-busy={!listing && !error}
      tabIndex={-1}
    >
      <button type="button" className={styles.close} aria-label="Close details" onClick={onClose}>
        <X size={20} aria-hidden="true" />
      </button>
      {error && <p role="alert">{error}</p>}
      {!listing && !error && (
        <>
          {known && (
            <>
              <h2>{known.title}</h2>
              <p>
                {known.company}. {formatLevel(known)}.
              </p>
            </>
          )}
          <Skeleton height={240} />
        </>
      )}
      {listing && <Details listing={listing} />}
    </aside>
  );
}

function Details({ listing }: { listing: ListingDetail }) {
  const facts: [string, string][] = [
    ["Pay", formatPay(listing)],
    ["Place", formatPlace(listing)],
    ["Way of working", formatWorkplace(listing)],
    ["Length", formatDuration(listing.duration_months)],
    ["Starts", formatMonth(listing.start_at)],
    ["For students finishing in", listing.graduation_years?.join(", ") ?? NOT_STATED],
    ["Posted", formatDate(listing.posted_at)],
    ["Closes", formatDate(listing.deadline_at)],
  ];
  return (
    <>
      <h2>{listing.title}</h2>
      <p>
        {listing.company}. {formatLevel(listing)}.
      </p>
      {listing.closed_at && (
        <p className={styles.closed}>The employer took this down on {formatDate(listing.closed_at)}.</p>
      )}
      {listing.warnings.length > 0 && (
        <div className={styles.warning}>
          <h3>Check this before you apply</h3>
          <ul>
            {listing.warnings.map((warning) => (
              <li key={warning.code}>
                {warning.reason} <q>{warning.quote}</q>
              </li>
            ))}
          </ul>
          <p>This is a warning from fixed rules, not a verdict on the employer.</p>
        </div>
      )}
      <dl className={styles.facts}>
        {facts.map(([name, value]) => (
          <div key={name}>
            <dt>{name}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      {listing.pay_quote && (
        <p className={styles.quote}>
          The listing says: <q>{listing.pay_quote}</q>
        </p>
      )}
      <div className={styles.actions}>
        <Button
          label={applyMethod(listing) === "site" ? APPLY_LABELS.site : "Open the application page"}
          variant="primary"
          size="lg"
          href={listing.apply_url}
          target="_blank"
          rel="noopener noreferrer"
          endContent={<ExternalLink size={16} aria-hidden="true" />}
          isDisabled={listing.closed_at !== null}
        />
        <SaveButton listing={listing} />
      </div>
      <MatchReasons listingId={listing.id} />
      <h3>About this opening</h3>
      <p className={styles.description}>{listing.description}</p>
      <h3>Where we found it</h3>
      <ul className={styles.sources}>
        {listing.sources.map((entry) => (
          <li key={entry.url}>
            <a href={entry.url} target="_blank" rel="noopener noreferrer">
              {SOURCE_NAMES[entry.source] ?? entry.source}
            </a>
            , checked {formatAge(entry.last_checked_at)}
          </li>
        ))}
      </ul>
    </>
  );
}
