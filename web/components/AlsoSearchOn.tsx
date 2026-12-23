import type { Filters } from "@/lib/types";
import styles from "./AlsoSearchOn.module.css";

const slug = (text: string) =>
  text
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");

/** Links that open the same search on sites whose listings we may not copy. */
function links(filters: Filters, field: string) {
  const isInternship = filters.kind === "internship";
  const what = [field, filters.words, isInternship ? "internship" : "jobs"].filter(Boolean).join(" ");
  const where = filters.city ?? filters.state ?? "India";
  const query = (values: Record<string, string>) => new URLSearchParams(values).toString();
  const internshalaField = slug(field || filters.words);
  const place = filters.city ? `-in-${slug(filters.city)}` : "";
  return [
    {
      name: "Internshala",
      url: `https://internshala.com/${isInternship ? "internships" : "jobs"}/${internshalaField ? `keywords-${internshalaField}/` : ""}`,
    },
    {
      name: "LinkedIn",
      url: `https://www.linkedin.com/jobs/search/?${query({ keywords: what, location: where })}`,
    },
    { name: "Naukri", url: `https://www.naukri.com/${slug(what.replace(/ jobs$/, ""))}-jobs${place}` },
    {
      name: "Unstop",
      url: `https://unstop.com/${isInternship ? "internships" : "jobs"}?${query({ searchTerm: field || filters.words })}`,
    },
    { name: "Wellfound", url: "https://wellfound.com/jobs" },
    { name: "Indeed", url: `https://in.indeed.com/jobs?${query({ q: what, l: where })}` },
  ];
}

export function AlsoSearchOn({
  filters,
  topics,
}: {
  filters: Filters;
  topics: { value: string; label: string }[];
}) {
  const field = topics.find((topic) => topic.value === filters.topic)?.label ?? "";
  return (
    <section className={styles.also}>
      <h2>Also search on</h2>
      <ul>
        {links(filters, field).map(({ name, url }) => (
          <li key={name}>
            <a href={url} target="_blank" rel="noopener noreferrer">
              {name}
              <span className="visually-hidden"> (opens in a new tab)</span>
            </a>
          </li>
        ))}
      </ul>
    </section>
  );
}
