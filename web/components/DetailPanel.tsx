"use client";

import { Button } from "@astryxdesign/core/Button";
import { ExternalLink, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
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
import type { ListingDetail } from "@/lib/types";
import styles from "./DetailPanel.module.css";
import { MatchReasons } from "./MatchReasons";
import { SaveButton } from "./SaveButton";

export function DetailPanel({ id, onClose }: { id: number; onClose: () => void }) {
  const [listing, setListing] = useState<ListingDetail | null>(null);
  const [error, setError] = useState("");
  const panel = useRef<HTMLElement>(null);

  useEffect(() => {
    let isCurrent = true;
    getListing(id).then(
      (found) => isCurrent && setListing(found),
      (problem) => isCurrent && setError(problem.message),
    );
    panel.current?.focus();
    const row = document.querySelector<HTMLElement>(`[data-listing="${id}"]`);
    return () => {
      isCurrent = false;
      if (panel.current?.contains(document.activeElement)) row?.focus();
    };
  }, [id]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && onClose();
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
