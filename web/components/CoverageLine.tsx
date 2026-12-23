import { formatAge } from "@/lib/format";
import type { Coverage } from "@/lib/types";
import styles from "./CoverageLine.module.css";

const DIRECTORIES = new Set(["himalayas", "remotive"]);

export function CoverageLine({ coverage }: { coverage: Coverage[] }) {
  return (
    <section className={styles.coverage} aria-label="Sources searched">
      <h2>Sources searched</h2>
      <ul>
        {coverage.map((entry) => (
          <li key={entry.source} suppressHydrationWarning>
            {entry.source === "himalayas" ? <a href="https://himalayas.app">{entry.label}</a> : null}
            {entry.source === "remotive" ? <a href="https://remotive.com">{entry.label}</a> : null}
            {DIRECTORIES.has(entry.source)
              ? ""
              : `${entry.label}, ${entry.companies} ${entry.companies === 1 ? "company" : "companies"}`}
            {entry.latest_check ? `: checked ${formatAge(entry.latest_check)}` : ": not read yet"}
            {entry.failing > 0 && `, ${entry.failing} could not be read last time`}
          </li>
        ))}
      </ul>
      <p>This is not every opening. Many employers advertise only on sites that do not allow reuse.</p>
    </section>
  );
}
