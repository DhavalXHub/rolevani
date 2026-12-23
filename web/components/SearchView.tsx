"use client";

import { Button } from "@astryxdesign/core/Button";
import { Selector } from "@astryxdesign/core/Selector";
import { useCallback, useEffect, useState } from "react";
import { listTopics } from "@/lib/api";
import type { FirstReply, Sort } from "@/lib/types";
import { useMe } from "@/lib/useMe";
import { useSearch } from "@/lib/useSearch";
import { AlsoSearchOn } from "./AlsoSearchOn";
import { CoverageLine } from "./CoverageLine";
import { DetailPanel } from "./DetailPanel";
import { FilterBar } from "./FilterBar";
import { ResultList, ResultSkeleton } from "./ResultList";
import { SearchBox } from "./SearchBox";
import styles from "./SearchView.module.css";

const EXAMPLES = ["Remote software internships", "Paid marketing internships", "Fresher jobs in Bengaluru"];
const SORTS: { value: Sort; label: string }[] = [
  { value: "newest", label: "Newest first" },
  { value: "oldest", label: "Oldest first" },
  { value: "match", label: "Best match" },
  { value: "pay", label: "Highest pay" },
  { value: "nearest", label: "Nearest" },
];

const INITIALS =
  /\b(ai|aiml|apm|asic|bdr|bim|cad|hr|hvac|ml|nlp|qa|scm|sde|sdet|sdr|seo|soc|sre|ui|ux|vlsi)\b/g;
const withInitials = (words: string) => words.replace(INITIALS, (word) => word.toUpperCase());

/** The API pages no further than this. Another filter is quicker than reading on. */
const MOST_SHOWN = 1000;

export function SearchView({ first }: { first: FirstReply | null }) {
  const { me } = useMe();
  const search = useSearch(first);
  const { filters, reply, unstated, understood, isLoading } = search;
  const [text, setText] = useState("");
  const [topics, setTopics] = useState<{ value: string; label: string }[]>([]);
  const [openId, setOpenId] = useState<number | null>(null);
  const hasPlace = filters.city !== null || filters.lat !== null;
  const canMatch = me?.signed_in === true || filters.words !== "" || filters.skills.length > 0;
  const close = useCallback(() => setOpenId(null), []);

  useEffect(() => {
    listTopics().then(setTopics, () => setTopics([]));
  }, []);

  const { firstRequest } = search;
  useEffect(() => {
    if (firstRequest) setText(firstRequest);
  }, [firstRequest]);

  function ask(sentence: string) {
    setText(sentence);
    setOpenId(null);
    void search.ask(sentence);
  }

  const total = reply?.totals.confirmed ?? 0;
  const known = [...(reply?.items ?? []), ...unstated].find((listing) => listing.id === openId);
  const notes = understood
    ? [
        ...Object.entries(understood.corrections).map(([typed, read]) => `Read “${typed}” as “${read}”.`),
        understood.topic_includes.length
          ? `This field covers ${understood.topic_includes.slice(0, 6).map(withInitials).join(", ")}.`
          : "",
        understood.unexplained.includes("near me")
          ? "To search near you, choose Place and then “Use my location”."
          : "",
        understood.unexplained.length ? `Not used: “${understood.unexplained.join(" ")}”.` : "",
      ].filter(Boolean)
    : [];

  return (
    <>
      <h1 className="visually-hidden">Search internships and jobs</h1>
      <SearchBox text={text} onText={setText} onSearch={ask} />
      {!understood && !text && (
        <p className={styles.examples}>
          <span>Try</span>
          {EXAMPLES.map((example) => (
            <button key={example} type="button" onClick={() => ask(example)}>
              {example}
            </button>
          ))}
        </p>
      )}
      <div className={styles.filters}>
        <FilterBar
          filters={filters}
          topics={topics}
          settled={search.settled}
          onChange={search.change}
          onClear={() => {
            setText("");
            void search.clear();
          }}
        />
        {notes.length > 0 && <p className={styles.notes}>{notes.join(" ")}</p>}
      </div>

      <div className={styles.columns} data-open={openId !== null || undefined}>
        <section aria-label="Results" aria-busy={isLoading}>
          <div className={styles.toolbar}>
            <p role="status">
              {isLoading
                ? "Searching"
                : reply && `${total.toLocaleString("en-IN")} ${total === 1 ? "opening" : "openings"}`}
            </p>
            {search.fresh > 0 && (
              <Button
                label={`Show ${search.fresh} new ${search.fresh === 1 ? "opening" : "openings"}`}
                onClick={search.showFresh}
              />
            )}
            <Selector
              label="Sort"
              isLabelHidden
              variant="ghost"
              size="lg"
              options={SORTS.filter((sort) =>
                sort.value === "nearest" ? hasPlace : sort.value !== "match" || canMatch,
              )}
              value={filters.sort}
              onChange={(sort) => sort && search.change({ sort: sort as Sort })}
            />
          </div>

          {search.error && (
            <div role="alert" className={styles.problem}>
              <p>{search.error}</p>
              <Button label="Try again" onClick={search.tryAgain} />
            </div>
          )}
          {!reply && isLoading && <ResultSkeleton />}
          {reply && (
            <div className={styles.results} data-stale={isLoading || undefined}>
              <ResultList items={reply.items} openId={openId} onOpen={setOpenId} label="Matching openings" />
              {reply.items.length < Math.min(total, MOST_SHOWN) && (
                <Button label="Show more" size="lg" clickAction={() => search.loadMore("confirmed")} />
              )}
              {!isLoading && total === 0 && (
                <div className={styles.none}>
                  <h2>Nothing matches all of these filters right now.</h2>
                  {reply.suggestions.length > 0 && (
                    <ul>
                      {reply.suggestions.map((offer) => (
                        <li key={offer.label}>
                          <Button
                            label={`${offer.label} (${offer.total.toLocaleString("en-IN")})`}
                            size="lg"
                            onClick={() => search.change(offer.filters)}
                          />
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
              {unstated.length > 0 && (
                <section className={styles.unstated}>
                  <h2>These may match, but do not say</h2>
                  <p>
                    {reply.totals.unstated.toLocaleString("en-IN")} more openings leave out something you
                    asked for, such as the pay, the level or the way of working. Check with the employer.
                  </p>
                  <ResultList
                    items={unstated}
                    openId={openId}
                    onOpen={setOpenId}
                    label="Openings that leave something out"
                  />
                  {unstated.length < Math.min(reply.totals.unstated, MOST_SHOWN) && (
                    <Button label="Show more" size="lg" clickAction={() => search.loadMore("unstated")} />
                  )}
                </section>
              )}
              <AlsoSearchOn filters={filters} topics={topics} />
              <CoverageLine coverage={reply.coverage} />
            </div>
          )}
        </section>
        {openId !== null && <DetailPanel key={openId} id={openId} known={known} onClose={close} />}
      </div>
    </>
  );
}
