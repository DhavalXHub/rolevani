"use client";

import { Button } from "@astryxdesign/core/Button";
import { useState } from "react";
import {
  type Application,
  changeApplication,
  type EmailPreview,
  previewEmail,
  sendEmail,
} from "@/lib/account";
import { connectGmail } from "@/lib/authClient";
import { formatAge } from "@/lib/format";
import { useMe } from "@/lib/useMe";
import { Problem } from "./AccountPage";
import styles from "./ApplicationEditor.module.css";

type Props = { application: Application; onChange: (application: Application) => void };

/** Show the exact message. Only a press on Send, for the message shown, sends it. */
export function EmailApply({ application, onChange }: Props) {
  const { me, refresh } = useMe();
  const [message, setMessage] = useState<EmailPreview | null>(null);
  const [error, setError] = useState("");

  if (application.send_started_at) {
    return (
      <p>
        {application.sent_at
          ? `Sent to ${application.sent?.to}, ${formatAge(application.sent_at)}.`
          : "Gmail did not confirm this message. Look in your Sent folder. It will not be sent again from here."}
      </p>
    );
  }

  async function attempt(action: () => Promise<unknown>) {
    setError("");
    try {
      await action();
    } catch (problem) {
      setMessage(null);
      setError((problem as Error).message);
    }
  }

  return (
    <>
      <Problem>{error}</Problem>
      {!message && (
        <div className={styles.row}>
          <Button
            label="Review the email"
            variant="primary"
            size="lg"
            isDisabled={!application.note.trim()}
            clickAction={() => attempt(async () => setMessage(await previewEmail(application.id)))}
          />
          <p className={styles.quiet}>Nothing is sent until you approve the exact message.</p>
        </div>
      )}
      {message && (
        <section className={styles.message} aria-label="The email that will be sent">
          <dl>
            <dt>From</dt>
            <dd>{message.from}</dd>
            <dt>To</dt>
            <dd>{message.to}</dd>
            <dt>Subject</dt>
            <dd>{message.subject}</dd>
            <dt>Attachment</dt>
            <dd>{message.attachment ?? "None. Upload your resume in Profile to attach it."}</dd>
          </dl>
          <pre>{message.body}</pre>
          <div className={styles.row}>
            {message.can_send ? (
              <Button
                label={`Send to ${message.to}`}
                variant="primary"
                size="lg"
                clickAction={() =>
                  attempt(async () => {
                    // The send can end the Gmail permission, and then the Connect button must come back.
                    onChange(await sendEmail(application.id, message.fingerprint).finally(refresh));
                  })
                }
              />
            ) : (
              <>
                <Button
                  label="Open in Gmail"
                  variant="primary"
                  size="lg"
                  href={message.compose_link}
                  target="_blank"
                  rel="noopener noreferrer"
                />
                {["interested", "prepared"].includes(application.status) ? (
                  <Button
                    label="I sent it"
                    size="lg"
                    clickAction={() =>
                      attempt(async () =>
                        onChange(await changeApplication(application.id, { status: "applied" })),
                      )
                    }
                  />
                ) : (
                  <p role="status">Marked as applied.</p>
                )}
              </>
            )}
            {me?.signed_in && me.may_send && !me.gmail_connected && (
              <Button
                label="Connect Gmail to send from here"
                variant="ghost"
                size="lg"
                clickAction={async () => {
                  const { error: refused } = await connectGmail(`/apply?id=${application.id}`);
                  if (refused) setError("Gmail did not open. Try again, or use Open in Gmail.");
                }}
              />
            )}
          </div>
          {!message.can_send && message.attachment && (
            <p className={styles.quiet}>Gmail opens without the attachment, so add your resume there.</p>
          )}
        </section>
      )}
    </>
  );
}
