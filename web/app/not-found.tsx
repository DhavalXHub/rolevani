import Link from "next/link";
import styles from "@/components/Article.module.css";

export default function NotFound() {
  return (
    <div className={styles.article}>
      <h1>This page does not exist</h1>
      <p>
        The address may be wrong, or the page was removed. <Link href="/">Search for openings</Link> instead.
      </p>
    </div>
  );
}
