import Link from "next/link";
import styles from "./Footer.module.css";

export function Footer() {
  return (
    <footer className={styles.footer}>
      <nav aria-label="About">
        <Link href="/privacy">Privacy</Link>
        <Link href="/extension">Browser extension</Link>
        <a href="https://github.com/DhavalXHub/rolevani">Source code</a>
      </nav>
      <p>
        City positions from <a href="https://www.geonames.org">GeoNames</a>, CC BY 4.0.
      </p>
    </footer>
  );
}
