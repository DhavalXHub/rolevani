"use client";

import { Button } from "@astryxdesign/core/Button";
import { CheckboxInput } from "@astryxdesign/core/CheckboxInput";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { type Application, deleteApplication, draftApplication, getApplications } from "@/lib/account";
import { APPLY_LABELS, payText } from "@/lib/format";
import { useLoad } from "@/lib/useLoad";
import { useMe } from "@/lib/useMe";
import { AccountPage, Problem } from "./AccountPage";
import styles from "./InterestedView.module.css";
import { PasteListing } from "./PasteListing";

export function InterestedView() {
  const { me } = useMe();
  const router = useRouter();
  const { data, setData, error, setError } = useLoad(getApplications, me?.signed_in === true);
  const [chosen, setChosen] = useState<number[]>([]);
  const [isPasting, setIsPasting] = useState(false);
  const saved = data?.filter((entry) => entry.status === "interested") ?? [];

  async function prepare() {
    setError("");
    const failed: Application[] = [];
    let reason = "";
    for (const entry of saved.filter(({ id }) => chosen.includes(id))) {
      try {
        const drafted = await draftApplication(entry.id);
        setData((entries) => entries?.map((other) => (other.id === entry.id ? drafted : other)) ?? null);
      } catch (problem) {
        failed.push(entry);
        reason = (problem as Error).message;
      }
    }
    if (failed.length === 0) return router.push("/apply");
    setChosen(failed.map(({ id }) => id));
    setError(`Not prepared: ${failed.map(({ snapshot }) => snapshot.title).join(", ")}. ${reason}`);
  }

  async function remove(entry: Application) {
    try {
      await deleteApplication(entry.id);
      setData((entries) => entries?.filter((other) => other.id !== entry.id) ?? null);
      setChosen((ids) => ids.filter((id) => id !== entry.id));
    } catch (problem) {
      setError((problem as Error).message);
    }
  }

  return (
    <AccountPage
      title="Interested"
      signedOutText="Keep the openings you like in one place, then prepare several applications together."
      action={
        <Button
          label={isPasting ? "Close" : "Paste a listing"}
          size="lg"
          onClick={() => setIsPasting(!isPasting)}
        />
      }
    >
      {isPasting && (
        <PasteListing
          onSaved={(entry) => {
            setData((entries) => [entry, ...(entries ?? [])]);
            setIsPasting(false);
          }}
        />
      )}
      <Problem>{error}</Problem>
      {data && saved.length === 0 && (
        <p className={styles.empty}>
          Nothing saved yet. Open a listing in <Link href="/">Search</Link> and choose Save.
        </p>
      )}
      {saved.length > 0 && (
        <>
          <ul className={styles.list}>
            {saved.map((entry) => (
              <li key={entry.id}>
                <CheckboxInput
                  label={`${entry.snapshot.title}, ${entry.snapshot.company}`}
                  description={[
                    payText(entry.snapshot),
                    APPLY_LABELS[entry.method],
                    entry.is_closed ? "Closed by the employer" : "",
                    entry.snapshot.warnings.length ? "Has a warning" : "",
                  ]
                    .filter(Boolean)
                    .join(". ")}
                  value={chosen.includes(entry.id)}
                  onChange={(isChosen) =>
                    setChosen(isChosen ? [...chosen, entry.id] : chosen.filter((id) => id !== entry.id))
                  }
                />
                <Button label="Remove" variant="ghost" clickAction={() => remove(entry)} />
              </li>
            ))}
          </ul>
          <div className={styles.actions}>
            <Button
              label={chosen.length > 1 ? `Prepare ${chosen.length} applications` : "Prepare application"}
              variant="primary"
              size="lg"
              isDisabled={chosen.length === 0}
              clickAction={prepare}
            />
            <p>This writes drafts only. Nothing is sent.</p>
          </div>
        </>
      )}
    </AccountPage>
  );
}
