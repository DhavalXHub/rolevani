"use client";

import { Skeleton } from "@astryxdesign/core/Skeleton";
import {
  APPLY_LABELS,
  applyMethod,
  formatAge,
  formatDate,
  formatLevel,
  formatPlace,
  NOT_STATED,
  payText,
  SOURCE_NAMES,
} from "@/lib/format";
import type { Listing } from "@/lib/types";
import styles from "./ResultList.module.css";

function Fact({ name, value }: { name: string; value: string }) {
  return (
    <span className={styles[name]} data-unknown={value === NOT_STATED || undefined}>
      <span className="visually-hidden">{name}: </span>
      {value}
    </span>
  );
}

function Row({
  listing,
  isOpen,
  onOpen,
}: {
  listing: Listing;
  isOpen: boolean;
  onOpen: (id: number) => void;
}) {
  const sources = [listing.source, ...(listing.also_on ?? []).filter((name) => name !== listing.source)];
  return (
    <li>
      <button
        type="button"
        className={styles.row}
        aria-expanded={isOpen}
        data-listing={listing.id}
        onClick={() => onOpen(listing.id)}
      >
        <span className={styles.title}>{listing.title}</span>
        <span className={styles.company}>
          {listing.company}
          <span className={styles.level}>{formatLevel(listing)}</span>
        </span>
        <Fact
          name="Place"
          value={
            formatPlace(listing) + (listing.distance != null ? `, ${Math.round(listing.distance)} km` : "")
          }
        />
        <Fact name="Pay" value={payText(listing)} />
        <Fact name="Posted" value={listing.posted_at ? formatDate(listing.posted_at) : "Date not stated"} />
        {/* "5 min ago" can change between the server and the browser, and that is fine. */}
        <span className={styles.meta} suppressHydrationWarning>
          {APPLY_LABELS[applyMethod(listing)]}
          {listing.duration_months !== null && `, ${Number(listing.duration_months)} months`}
          {listing.deadline_at && `, closes ${formatDate(listing.deadline_at)}`}
          {`. ${sources.map((name) => SOURCE_NAMES[name] ?? name).join(" and ")}, checked ${formatAge(listing.last_checked_at)}`}
          {listing.warning_count > 0 && <strong> Read the warning first</strong>}
        </span>
      </button>
    </li>
  );
}

type Props = { items: Listing[]; openId: number | null; onOpen: (id: number) => void; label: string };

export function ResultList({ items, openId, onOpen, label }: Props) {
  return (
    <ul className={styles.list} aria-label={label}>
      {items.map((listing) => (
        <Row key={listing.id} listing={listing} isOpen={listing.id === openId} onOpen={onOpen} />
      ))}
    </ul>
  );
}

const PLACEHOLDER_ROWS = ["a", "b", "c", "d", "e", "f"];

export function ResultSkeleton() {
  return (
    <div className={styles.list} aria-hidden="true">
      {PLACEHOLDER_ROWS.map((row, index) => (
        <div key={row} className={styles.placeholder}>
          <Skeleton width="45%" height={18} index={index} />
          <Skeleton width="70%" height={14} index={index} />
        </div>
      ))}
    </div>
  );
}
