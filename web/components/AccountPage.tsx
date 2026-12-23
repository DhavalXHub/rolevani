"use client";

import { Button } from "@astryxdesign/core/Button";
import { Skeleton } from "@astryxdesign/core/Skeleton";
import { usePathname } from "next/navigation";
import { type ReactNode, useState } from "react";
import { signIn } from "@/lib/authClient";
import { useMe } from "@/lib/useMe";
import styles from "./AccountPage.module.css";

type Props = { title: string; signedOutText: string; action?: ReactNode; children: ReactNode };

/** The frame of every page that needs an account. Guests see what the page is for and how to sign in. */
export function AccountPage({ title, signedOutText, action, children }: Props) {
  const { me } = useMe();
  const path = usePathname();
  const [error, setError] = useState("");

  async function start() {
    const { error: problem } = await signIn(path);
    if (problem) setError("Google sign-in did not start. Try again in a minute.");
  }

  return (
    <div className={styles.page}>
      <div className={styles.head}>
        <h1>{title}</h1>
        {me?.signed_in && action}
      </div>
      {me === null && <Skeleton height={120} />}
      {me?.signed_in === false && (
        <div className={styles.signedOut}>
          <p>{signedOutText}</p>
          <Button label="Sign in with Google" variant="primary" size="lg" clickAction={start} />
          {error && <p role="alert">{error}</p>}
          <p className={styles.small}>
            We read your name and email address, nothing else. Searching needs no account.
          </p>
        </div>
      )}
      {me?.signed_in && children}
    </div>
  );
}

export function Problem({ children }: { children: string }) {
  return children ? (
    <p role="alert" className={styles.problem}>
      {children}
    </p>
  ) : null;
}
