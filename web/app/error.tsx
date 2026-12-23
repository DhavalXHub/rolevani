"use client";

import { Button } from "@astryxdesign/core/Button";
import styles from "@/components/Article.module.css";

export default function ErrorPage({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className={styles.article}>
      <h1>This page stopped working</h1>
      <p>Your saved data is safe. Try again, or reload the page.</p>
      <Button label="Try again" variant="primary" size="lg" onClick={reset} />
      {error.digest && <p>If it keeps happening, report this code: {error.digest}</p>}
    </div>
  );
}
