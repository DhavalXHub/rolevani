"use client";

import Link from "next/link";
import { useCallback } from "react";
import { getMatches } from "@/lib/account";
import { useLoad } from "@/lib/useLoad";
import { useMe } from "@/lib/useMe";
import styles from "./DetailPanel.module.css";

/** How the listing fits the confirmed profile, with the points behind the score. */
export function MatchReasons({ listingId }: { listingId: number }) {
  const { me } = useMe();
  const load = useCallback(() => getMatches([listingId]), [listingId]);
  const { data } = useLoad(load, me?.signed_in === true);
  if (!data) return null;
  const match = data[listingId];
  if (!match) {
    return (
      <p className={styles.match}>
        <Link href="/profile">Confirm your profile</Link> to see how this fits you.
      </p>
    );
  }
  return (
    <section className={styles.match}>
      <h3>
        {match.score === null
          ? "It states too little to score"
          : `${match.score} out of 100 for your profile`}
      </h3>
      {match.blockers.length > 0 && <p className={styles.blockers}>{match.blockers.join(" ")}</p>}
      <ul>
        {match.parts.map((part) => (
          <li key={part.name}>
            <span>{part.reason}</span>
            <span className={styles.points}>
              {part.points} of {part.of}
            </span>
          </li>
        ))}
      </ul>
      {match.missing.length > 0 && <p>Not in your profile: {match.missing.join(", ")}.</p>}
    </section>
  );
}
