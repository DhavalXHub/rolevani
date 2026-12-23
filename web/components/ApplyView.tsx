"use client";

import { Button } from "@astryxdesign/core/Button";
import Link from "next/link";
import { useEffect, useState } from "react";
import { type Application, getApplications, getProfile } from "@/lib/account";
import { useLoad } from "@/lib/useLoad";
import { useMe } from "@/lib/useMe";
import { AccountPage, Problem } from "./AccountPage";
import { ApplicationEditor, type Unsaved } from "./ApplicationEditor";
import styles from "./ApplyView.module.css";

const OPEN = new Set(["interested", "prepared"]);
/** Outside the page, so that a note typed here is still there after a look at the profile. */
const unsaved = new Map<number, Unsaved>();

export function ApplyView() {
  const { me } = useMe();
  const { data, setData, error } = useLoad(getApplications, me?.signed_in === true);
  const { data: profile, error: profileError, reload } = useLoad(getProfile, me?.signed_in === true);
  const [openId, setOpenId] = useState<number | null>(null);

  useEffect(() => {
    const id = Number(new URLSearchParams(window.location.search).get("id"));
    if (id) setOpenId(id);
  }, []);

  const listed = data?.filter((entry) => OPEN.has(entry.status) || entry.id === openId) ?? [];
  const current = listed.find((entry) => entry.id === openId) ?? listed[0];

  function open(id: number) {
    setOpenId(id);
    window.history.replaceState(null, "", `/apply?id=${id}`);
  }
  function replace(changed: Application) {
    // Keep it on screen after it is sent, so that the confirmation can be read.
    setOpenId(changed.id);
    setData(
      (entries) =>
        entries?.map((entry) => (entry.id === changed.id ? { ...entry, ...changed } : entry)) ?? null,
    );
  }

  return (
    <AccountPage
      title="Apply"
      signedOutText="Prepare a note and answers from your own details, check them, then apply."
    >
      <Problem>{error || profileError}</Problem>
      {profileError && <Button label="Try again" size="lg" clickAction={reload} />}
      {profile && !profile.confirmed_at && (
        <Problem>Confirm your profile first. Drafts use only the details you have confirmed.</Problem>
      )}
      {profile && !profile.confirmed_at && <Link href="/profile">Go to your profile</Link>}
      {data && listed.length === 0 && (
        <p className={styles.empty}>
          Nothing to prepare. Save a listing from <Link href="/">Search</Link> first.
        </p>
      )}
      {current && profile && (
        <div className={styles.columns}>
          <nav aria-label="Applications">
            <ul className={styles.list}>
              {listed.map((entry) => (
                <li key={entry.id}>
                  <button
                    type="button"
                    aria-current={entry.id === current.id ? "true" : undefined}
                    onClick={() => open(entry.id)}
                  >
                    <strong>{entry.snapshot.title}</strong>
                    <span>{entry.snapshot.company}</span>
                  </button>
                </li>
              ))}
            </ul>
          </nav>
          <ApplicationEditor
            key={current.id}
            application={current}
            profile={profile}
            unsaved={unsaved}
            onChange={replace}
          />
        </div>
      )}
    </AccountPage>
  );
}
