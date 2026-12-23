"use client";

import { AlertDialog } from "@astryxdesign/core/AlertDialog";
import { Button } from "@astryxdesign/core/Button";
import { CheckboxInput } from "@astryxdesign/core/CheckboxInput";
import { useRef, useState } from "react";
import {
  deleteAccount,
  deleteResume,
  disconnectGmail,
  type Facts,
  getProfile,
  saveProfile,
  uploadResume,
} from "@/lib/account";
import { authClient } from "@/lib/authClient";
import { formatAge } from "@/lib/format";
import { useLoad } from "@/lib/useLoad";
import { useMe } from "@/lib/useMe";
import { AccountPage, Problem } from "./AccountPage";
import { DownloadButton } from "./DownloadButton";
import { ProfileForm } from "./ProfileForm";
import styles from "./ProfileView.module.css";

/** Take suggested values for empty fields only, so an upload never replaces what the user typed. */
function fillGaps(facts: Facts, suggested: Facts): Facts {
  const merged = { ...facts } as Record<string, unknown>;
  for (const [name, value] of Object.entries(suggested)) {
    const now = merged[name];
    if (now === "" || now === null || (Array.isArray(now) && now.length === 0)) merged[name] = value;
  }
  return { ...(merged as Facts), skills: [...new Set([...facts.skills, ...suggested.skills])].slice(0, 40) };
}

export function ProfileView() {
  const { me, refresh } = useMe();
  const { data, setData, error, setError, reload } = useLoad(getProfile, me?.signed_in === true);
  const [hasConsent, setHasConsent] = useState(false);
  const [isReading, setIsReading] = useState(false);
  const [version, setVersion] = useState(0);
  const [isDeleting, setIsDeleting] = useState(false);
  const [message, setMessage] = useState("");
  const file = useRef<HTMLInputElement>(null);
  const typed = useRef<Facts | null>(null);
  const [isLeaving, setIsLeaving] = useState(false);

  async function attempt(action: () => Promise<unknown>) {
    setError("");
    setMessage("");
    try {
      await action();
    } catch (problem) {
      setError((problem as Error).message);
    }
  }

  async function read(chosen: File | undefined) {
    if (!chosen || !data) return;
    setIsReading(true);
    await attempt(async () => {
      const { filename, suggested } = await uploadResume(chosen);
      setData({
        facts: fillGaps(typed.current ?? data.facts, suggested),
        confirmed_at: null,
        resume: { filename, uploaded_at: new Date().toISOString() },
      });
      setVersion((times) => times + 1);
      setMessage("We filled the empty fields from your resume. Check every field, then confirm.");
    });
    setIsReading(false);
    if (file.current) file.current.value = "";
  }

  async function save(facts: Facts) {
    setMessage("");
    try {
      setData(await saveProfile(facts, true));
      setMessage("Your profile is confirmed. Drafts and match scores now use it.");
      return "";
    } catch (problem) {
      // Shown beside the button, because the top of this long page is out of sight.
      return (problem as Error).message;
    }
  }

  return (
    <AccountPage
      title="Profile"
      signedOutText="Add your details once. They fill applications and show how well each opening fits you."
    >
      <Problem>{error}</Problem>
      <p role="status" className={message ? styles.message : "visually-hidden"}>
        {message}
      </p>
      {data && (
        <>
          <section className={styles.section}>
            <h2>Resume</h2>
            {data.resume ? (
              <div className={styles.row}>
                <a href="/api/py/resume">{data.resume.filename}</a>
                <span>added {formatAge(data.resume.uploaded_at)}</span>
                <Button
                  label="Delete resume"
                  variant="ghost"
                  clickAction={() =>
                    attempt(async () => {
                      await deleteResume();
                      setData((current) => current && { ...current, resume: null });
                    })
                  }
                />
              </div>
            ) : (
              <p>PDF, up to 2 MB. We suggest your details from it, and you check them.</p>
            )}
            <CheckboxInput
              label="Store my resume so I can attach it to applications"
              description="Only you can open it. Delete it here at any time."
              value={hasConsent}
              onChange={setHasConsent}
            />
            <input
              ref={file}
              id="resume"
              type="file"
              accept="application/pdf"
              className="visually-hidden"
              tabIndex={-1}
              aria-label="Resume file"
              onChange={(event) => read(event.target.files?.[0])}
            />
            <Button
              label={data.resume ? "Replace resume" : "Choose a PDF"}
              size="lg"
              isDisabled={!hasConsent}
              isLoading={isReading}
              onClick={() => file.current?.click()}
            />
          </section>
          <ProfileForm
            key={version}
            facts={data.facts}
            isConfirmed={data.confirmed_at !== null}
            typed={typed}
            onSave={save}
          />
          <section className={styles.section}>
            <h2>Account and data</h2>
            {me?.signed_in && me.gmail_connected && (
              <div className={styles.row}>
                <p>Gmail is connected for sending applications you approve.</p>
                <Button
                  label="Disconnect Gmail"
                  clickAction={() =>
                    attempt(async () => {
                      await disconnectGmail();
                      refresh();
                    })
                  }
                />
              </div>
            )}
            <div className={styles.row}>
              <DownloadButton label="Download my data" href="/api/py/export" />
              <Button
                label="Sign out"
                size="lg"
                clickAction={async () => {
                  await authClient.signOut();
                  window.location.assign("/");
                }}
              />
              <Button
                label="Delete my account"
                variant="destructive"
                size="lg"
                onClick={() => setIsDeleting(true)}
              />
            </div>
          </section>
          <AlertDialog
            isOpen={isDeleting}
            onOpenChange={setIsDeleting}
            title="Delete your account?"
            description="This removes your profile, resume, saved openings and applications. It cannot be undone."
            actionLabel="Delete everything"
            isActionLoading={isLeaving}
            onAction={async () => {
              setIsLeaving(true);
              await attempt(async () => {
                await deleteAccount();
                window.location.assign("/");
              });
              // Reached with a problem to show, which the dialog would cover.
              setIsLeaving(false);
              setIsDeleting(false);
            }}
          />
        </>
      )}
      {error && !data && <Button label="Try again" size="lg" clickAction={reload} />}
    </AccountPage>
  );
}
