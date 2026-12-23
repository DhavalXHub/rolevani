"use client";

import { Selector } from "@astryxdesign/core/Selector";
import Link from "next/link";
import { type Application, changeApplication, getApplications, STATUSES, type Status } from "@/lib/account";
import { formatAge, formatDate } from "@/lib/format";
import { useLoad } from "@/lib/useLoad";
import { useMe } from "@/lib/useMe";
import { AccountPage, Problem } from "./AccountPage";
import styles from "./TrackerView.module.css";

const LABELS: Record<Status, string> = {
  interested: "Interested",
  prepared: "Prepared",
  applied: "Applied",
  interview: "Interview",
  offer: "Offer",
  closed: "Closed",
};
const OPTIONS = STATUSES.map((status) => ({ value: status, label: LABELS[status] }));

export function TrackerView() {
  const { me } = useMe();
  const { data, setData, error, setError } = useLoad(getApplications, me?.signed_in === true);

  async function move(entry: Application, status: Status) {
    try {
      const changed = await changeApplication(entry.id, { status });
      setData((entries) => entries?.map((other) => (other.id === entry.id ? changed : other)) ?? null);
      setError("");
    } catch (problem) {
      setError((problem as Error).message);
    }
  }

  return (
    <AccountPage title="Tracker" signedOutText="See where each application stands, what was sent and when.">
      <Problem>{error}</Problem>
      {data?.length === 0 && (
        <p className={styles.empty}>
          No applications yet. Save a listing from <Link href="/">Search</Link> to start.
        </p>
      )}
      {data && data.length > 0 && (
        <table className={styles.table}>
          <thead>
            <tr>
              <th scope="col">Opening</th>
              <th scope="col">Last change</th>
              <th scope="col">Sent</th>
              <th scope="col">Status</th>
            </tr>
          </thead>
          <tbody>
            {data.map((entry) => (
              <tr key={entry.id}>
                <th scope="row">
                  <Link href={`/apply?id=${entry.id}`}>{entry.snapshot.title}</Link>
                  <span>
                    {entry.snapshot.company}
                    {entry.is_closed && ". The employer closed this listing"}
                  </span>
                </th>
                <td data-label="Last change">{formatAge(entry.updated_at)}</td>
                <td data-label="Sent">
                  {entry.sent_at && entry.sent
                    ? `${formatDate(entry.sent_at)} to ${entry.sent.to}`
                    : entry.send_started_at
                      ? "Not confirmed, check your Sent folder"
                      : "Not from here"}
                </td>
                <td>
                  <Selector
                    label={`Status of ${entry.snapshot.title}`}
                    isLabelHidden
                    size="lg"
                    options={OPTIONS}
                    value={entry.status}
                    onChange={(status) => status && move(entry, status as Status)}
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </AccountPage>
  );
}
