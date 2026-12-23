"use client";

import { Button } from "@astryxdesign/core/Button";
import { TextArea } from "@astryxdesign/core/TextArea";
import { TextInput } from "@astryxdesign/core/TextInput";
import { useEffect, useState } from "react";
import { type Application, changeApplication, draftApplication, type Profile } from "@/lib/account";
import { payText } from "@/lib/format";
import { Problem } from "./AccountPage";
import styles from "./ApplicationEditor.module.css";
import { EmailApply } from "./EmailApply";
import { SiteApply } from "./SiteApply";

export type Unsaved = Pick<Application, "subject" | "note" | "answers">;
type Props = {
  application: Application;
  profile: Profile;
  /** What was typed but not saved, for each application, so that looking at another one loses nothing. */
  unsaved: Map<number, Unsaved>;
  onChange: (application: Application) => void;
};

/** Name the profile entry behind a claim, for example "project-1". */
function describeFact(id: string, { facts }: Profile) {
  const [kind, number] = id.split("-");
  const at = Number(number) - 1;
  const names: Record<string, string | undefined> = {
    skill: facts.skills[at],
    study: facts.studies[at]?.course,
    work: facts.work[at]?.role,
    project: facts.projects[at]?.name,
    city: facts.city,
    available: facts.available_from,
  };
  return names[kind ?? ""] ?? "an entry you have since changed";
}

export function ApplicationEditor({ application, profile, unsaved, onChange }: Props) {
  const typed = unsaved.get(application.id) ?? application;
  const [subject, setSubject] = useState(typed.subject);
  const [note, setNote] = useState(typed.note);
  const [answers, setAnswers] = useState(typed.answers);
  const [error, setError] = useState("");
  const [isWorking, setIsWorking] = useState(false);
  const { snapshot, method } = application;
  const isSent = application.send_started_at !== null;
  const isChanged =
    subject !== application.subject ||
    note !== application.note ||
    JSON.stringify(answers) !== JSON.stringify(application.answers);

  useEffect(() => {
    if (isChanged) unsaved.set(application.id, { subject, note, answers });
    else unsaved.delete(application.id);
  });

  function show(changed: Application) {
    setSubject(changed.subject);
    setNote(changed.note);
    setAnswers(changed.answers);
    onChange(changed);
  }

  async function attempt(action: () => Promise<void>) {
    setError("");
    setIsWorking(true);
    try {
      await action();
    } catch (problem) {
      setError((problem as Error).message);
    }
    setIsWorking(false);
  }

  return (
    <article className={styles.editor}>
      <header>
        <h2>{snapshot.title}</h2>
        <p>
          {snapshot.company}. {payText(snapshot)}.
        </p>
        {application.is_closed && <p className={styles.notice}>The employer closed this listing.</p>}
      </header>
      {snapshot.warnings.length > 0 && (
        <div className={styles.notice}>
          <strong>Check this before you apply</strong>
          {snapshot.warnings.map((warning) => (
            <p key={warning.code}>{warning.reason}</p>
          ))}
        </div>
      )}
      {!isSent && (
        <div className={styles.row}>
          <Button
            label={note ? "Write a new draft" : "Write a draft from my profile"}
            size="lg"
            isDisabled={!profile.confirmed_at}
            isLoading={isWorking}
            onClick={() =>
              attempt(async () => {
                // A draft writes no subject, so one that was typed stays.
                const drafted = await draftApplication(application.id);
                show({ ...drafted, subject: application.subject });
                setSubject(subject);
              })
            }
          />
          {note && <p className={styles.quiet}>A new draft replaces the note and answers.</p>}
        </div>
      )}
      <Problem>{error}</Problem>
      {method === "email" && (
        <TextInput label="Subject" size="lg" value={subject} onChange={setSubject} isReadOnly={isSent} />
      )}
      {isSent ? (
        <pre className={styles.sent}>{application.sent?.body}</pre>
      ) : (
        <TextArea label="Your note" rows={9} value={note} onChange={setNote} isReadOnly={isWorking} />
      )}
      {application.claims.length > 0 && !isSent && (
        <details className={styles.claims}>
          <summary>Where each claim in the draft comes from</summary>
          <ul>
            {application.claims.map((claim) => (
              <li key={claim.text}>
                <q>{claim.text}</q>
                <span>{claim.facts.map((id) => describeFact(id, profile)).join(", ")}</span>
              </li>
            ))}
          </ul>
        </details>
      )}
      {method !== "email" &&
        answers.map((entry, index) => (
          <TextArea
            key={entry.question}
            label={entry.question}
            rows={4}
            value={entry.answer}
            isReadOnly={isWorking}
            onChange={(answer) =>
              setAnswers(answers.map((other, at) => (at === index ? { ...other, answer } : other)))
            }
          />
        ))}
      {isChanged && !isSent && (
        <div className={styles.row}>
          <Button
            label="Save changes"
            variant="primary"
            size="lg"
            isLoading={isWorking}
            onClick={() =>
              attempt(async () => show(await changeApplication(application.id, { subject, note, answers })))
            }
          />
          <p className={styles.quiet}>Save before you apply.</p>
        </div>
      )}
      {!isChanged &&
        (method === "email" ? (
          <EmailApply
            key={`${application.subject}\n${application.note}`}
            application={application}
            onChange={show}
          />
        ) : (
          <SiteApply application={application} profile={profile} onChange={show} />
        ))}
    </article>
  );
}
