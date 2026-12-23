"use client";

import { Button } from "@astryxdesign/core/Button";
import { ExternalLink } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { type Application, changeApplication, type Profile } from "@/lib/account";
import { fillForm, hasExtension, onFillProblem } from "@/lib/extension";
import { Problem } from "./AccountPage";
import styles from "./ApplicationEditor.module.css";
import { Copy } from "./Copy";
import { DownloadButton } from "./DownloadButton";

type Props = { application: Application; profile: Profile; onChange: (application: Application) => void };

/** Applying on the employer's own page, with the form filled by the extension where that is possible. */
export function SiteApply({ application, profile, onChange }: Props) {
  const [error, setError] = useState("");
  const [needsExtension, setNeedsExtension] = useState(false);
  const { snapshot, method, note, answers } = application;
  useEffect(() => onFillProblem(setError), []);
  const { facts } = profile;
  const details = [
    ["name", facts.full_name],
    ["email", facts.email],
    ["phone", facts.phone],
    ["LinkedIn link", facts.linkedin],
    ["GitHub link", facts.github],
  ].filter((entry): entry is [string, string] => Boolean(entry[1]));

  async function fill() {
    if (!hasExtension()) {
      setNeedsExtension(true);
      return;
    }
    try {
      await fillForm(application, profile);
    } catch (problem) {
      setError((problem as Error).message);
    }
  }

  async function markApplied() {
    try {
      onChange(await changeApplication(application.id, { status: "applied" }));
    } catch (problem) {
      setError((problem as Error).message);
    }
  }

  return (
    <>
      <div className={styles.row}>
        {method === "form" && (
          <Button label="Fill the form for me" variant="primary" size="lg" onClick={fill} />
        )}
        {snapshot.apply_url && (
          <Button
            label="Open the application page"
            variant={method === "form" ? "secondary" : "primary"}
            size="lg"
            href={snapshot.apply_url}
            target="_blank"
            rel="noopener noreferrer"
            endContent={<ExternalLink size={16} aria-hidden="true" />}
          />
        )}
      </div>
      {method === "form" && !needsExtension && (
        <p className={styles.quiet}>You check the filled form and press Submit yourself.</p>
      )}
      {needsExtension && (
        <p className={styles.notice}>
          Filling forms needs the Rolevani browser extension. <Link href="/extension">See how to add it</Link>
          , or copy your answers below.
        </p>
      )}
      <h3>Copy your details</h3>
      <div className={styles.row}>
        {details.map(([what, text]) => (
          <Copy key={what} what={what} text={text} />
        ))}
        {note && <Copy what="note" text={note} />}
        {answers.map((entry, index) => (
          <Copy key={entry.question} what={`answer ${index + 1}`} text={entry.answer} />
        ))}
        {profile.resume && <DownloadButton label="Download resume" href="/api/py/resume" />}
      </div>
      <Problem>{error}</Problem>
      {(application.status === "interested" || application.status === "prepared") && (
        <div className={styles.row}>
          <Button label="I submitted it" size="lg" clickAction={markApplied} />
          <p className={styles.quiet}>Marks this as applied in your tracker.</p>
        </div>
      )}
    </>
  );
}
