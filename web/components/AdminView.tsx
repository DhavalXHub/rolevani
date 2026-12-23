"use client";

import { Button } from "@astryxdesign/core/Button";
import { Switch } from "@astryxdesign/core/Switch";
import { api, send } from "@/lib/api";
import { formatAge } from "@/lib/format";
import type { Coverage } from "@/lib/types";
import { useLoad } from "@/lib/useLoad";
import { useMe } from "@/lib/useMe";
import { AccountPage, Problem } from "./AccountPage";
import styles from "./AdminView.module.css";

type Overview = {
  coverage: Coverage[];
  runs: {
    id: number;
    trigger: string;
    started_at: string;
    finished_at: string | null;
    feeds_checked: number | null;
    feeds_failed: number | null;
    added: number | null;
    closed: number | null;
  }[];
  failing: {
    id: number;
    source: string;
    slug: string;
    failures: number;
    last_error: string | null;
    enabled: boolean;
  }[];
  settings: Record<string, boolean>;
  limits: Record<string, { each: number; everyone: number; seconds: number }>;
  today: { action: string; used: number }[];
  database_mb: number;
  audit: { what: string; detail: Record<string, unknown>; at: string }[];
};

const STALE_HOURS = 3;
const SETTINGS: Record<string, string> = {
  ai_enabled: "Drafting and voice through outside models",
  sending_enabled: "Sending email",
};
const getOverview = () => api<Overview>("/admin");

export function AdminView() {
  const { me } = useMe();
  const { data, error, setError, reload } = useLoad(getOverview, me?.signed_in === true);
  const last = data?.runs.find((run) => run.finished_at);
  const isStale = !last || Date.now() - new Date(last.started_at).getTime() > STALE_HOURS * 3_600_000;

  async function change(path: string, on: boolean) {
    try {
      await send(path, { on }, "PUT");
      await reload();
    } catch (problem) {
      setError((problem as Error).message);
    }
  }

  return (
    <AccountPage title="Admin" signedOutText="This page is for the person who runs Rolevani.">
      <Problem>{error}</Problem>
      {data && (
        <div className={styles.sections}>
          {isStale && (
            <Problem>
              {`The background refresh has not finished in ${STALE_HOURS} hours. Check the Refresh listings workflow on GitHub.`}
            </Problem>
          )}
          <section>
            <h2>Switches</h2>
            {Object.entries(SETTINGS).map(([name, label]) => (
              <Switch
                key={name}
                label={label}
                value={data.settings[name] === true}
                onChange={(on) => change(`/admin/settings/${name}`, on)}
              />
            ))}
          </section>
          <section>
            <h2>Refresh runs</h2>
            {data.runs.length === 0 && <p>None yet.</p>}
            <ul>
              {data.runs.map((run) => (
                <li key={run.id}>
                  {formatAge(run.started_at)}, {run.trigger}:{" "}
                  {run.finished_at
                    ? `${run.feeds_checked} checked, ${run.feeds_failed} failed, ${run.added} added, ${run.closed} closed`
                    : "not finished"}
                </li>
              ))}
            </ul>
          </section>
          <section>
            <h2>Sources with problems</h2>
            {data.failing.length === 0 && <p>None.</p>}
            <ul>
              {data.failing.map((feed) => (
                <li key={feed.id} className={styles.feed}>
                  <span>
                    {feed.source}, {feed.slug}: failed {feed.failures} times. {feed.last_error}
                  </span>
                  <Button
                    label={feed.enabled ? "Turn off" : "Turn on"}
                    clickAction={() => change(`/admin/feeds/${feed.id}`, !feed.enabled)}
                  />
                </li>
              ))}
            </ul>
          </section>
          <section>
            <h2>Use in the last day</h2>
            <p>Database: {data.database_mb} MB of 500 MB.</p>
            <ul>
              {data.today.map(({ action, used }) => (
                <li key={action}>
                  {action}: {used}
                </li>
              ))}
            </ul>
          </section>
          <section>
            <h2>Changes by the admin</h2>
            {data.audit.length === 0 && <p>None yet.</p>}
            <ul>
              {data.audit.map((entry) => (
                <li key={entry.at}>
                  {formatAge(entry.at)}: {entry.what} {JSON.stringify(entry.detail)}
                </li>
              ))}
            </ul>
          </section>
        </div>
      )}
    </AccountPage>
  );
}
