"use client";

import { Button } from "@astryxdesign/core/Button";
import { Popover } from "@astryxdesign/core/Popover";
import { Selector } from "@astryxdesign/core/Selector";
import { ChevronDown, LocateFixed, X } from "lucide-react";
import { type CSSProperties, useCallback, useEffect, useId, useRef, useState } from "react";
import { api } from "@/lib/api";
import { formatMonth } from "@/lib/format";
import { type Filters, NO_FILTERS } from "@/lib/types";
import styles from "./FilterBar.module.css";

type Option = { value: string; label: string };
type Change = (change: Partial<Filters>) => void;

const KINDS: Option[] = [
  { value: "internship", label: "Internships" },
  { value: "job", label: "Jobs" },
];
const PAY: Option[] = [
  { value: "paid", label: "Any stated pay" },
  { value: "5000", label: "₹5,000 a month or more" },
  { value: "10000", label: "₹10,000 a month or more" },
  { value: "20000", label: "₹20,000 a month or more" },
  { value: "50000", label: "₹50,000 a month or more" },
];
const POSTED: Option[] = [
  { value: "1", label: "Last 24 hours" },
  { value: "7", label: "Last 7 days" },
  { value: "30", label: "Last 30 days" },
];
const WORKPLACES: Option[] = [
  { value: "remote", label: "Remote" },
  { value: "hybrid", label: "Hybrid" },
  { value: "office", label: "In office" },
];
const LEVELS: Option[] = [
  { value: "fresher", label: "Student or fresher" },
  { value: "experienced", label: "Experienced" },
];
const DURATIONS: Option[] = [
  { value: "2", label: "Up to 2 months" },
  { value: "3", label: "Up to 3 months" },
  { value: "6", label: "Up to 6 months" },
];
const DISTANCES = [10, 25, 50, 100, 200];

function nextMonths(): Option[] {
  const today = new Date();
  return Array.from({ length: 8 }, (_, index) => {
    const month = new Date(Date.UTC(today.getFullYear(), today.getMonth() + index, 15));
    const value = month.toISOString().slice(0, 7);
    return { value, label: `Starts ${formatMonth(value)}` };
  });
}

function graduationYears(): Option[] {
  const first = new Date().getFullYear();
  return [0, 1, 2, 3, 4].map((add) => ({ value: String(first + add), label: `Finishing in ${first + add}` }));
}

function withCurrent(options: Option[], value: string | null, label: string) {
  return value && !options.some((option) => option.value === value)
    ? [...options, { value, label }]
    : options;
}

type ChoiceProps = {
  label: string;
  options: Option[];
  value: string | null;
  onChange: (value: string | null) => void;
  order: number;
};

function Choice({ label, options, value, onChange, order }: ChoiceProps) {
  return (
    <div
      className={styles.filter}
      data-set={value !== null || undefined}
      style={{ "--order": order } as CSSProperties}
    >
      <Selector
        label={label}
        options={options}
        value={value}
        onChange={onChange}
        placeholder={label}
        isLabelHidden
        hasClear
        hasSearch={options.length > 10}
        size="lg"
        presentation="adaptive"
      />
    </div>
  );
}

type Places = { cities: Record<string, string>; states: string[] };

function PlaceFilter({ filters, onChange, order }: { filters: Filters; onChange: Change; order: number }) {
  const [isOpen, setIsOpen] = useState(false);
  const chosen = filters.city ?? filters.state ?? "";
  const [place, setPlace] = useState(chosen);
  const [problem, setProblem] = useState("");
  const [places, setPlaces] = useState<Places | null>(null);
  const loading = useRef<Promise<Places | null> | null>(null);
  const listId = useId();
  const isNearMe = filters.lat !== null;
  const isSet = chosen !== "" || isNearMe;

  useEffect(() => setPlace(chosen), [chosen]);
  /** Load the list once. After a failure the next call tries again. */
  const loadPlaces = useCallback(() => {
    loading.current ??= api<Places>("/places").then(
      (found) => {
        setPlaces(found);
        return found;
      },
      () => {
        loading.current = null;
        return null;
      },
    );
    return loading.current;
  }, []);
  useEffect(() => {
    if (isOpen) void loadPlaces();
  }, [isOpen, loadPlaces]);

  async function apply() {
    // Someone may type faster than the list loads.
    const places = await loadPlaces();
    const typed = place.trim().toLowerCase();
    const isTyped = (name: string) => name.toLowerCase() === typed;
    const city = Object.entries(places?.cities ?? {}).find(([name]) => isTyped(name))?.[1] ?? null;
    const state = city ? null : (places?.states.find(isTyped) ?? null);
    if (typed && !city && !state) {
      setProblem(
        places
          ? "That place is not in our list. Try the nearest larger city."
          : "The list of places did not load. Please try again.",
      );
      return;
    }
    onChange({ city, state, lat: null, lon: null });
    setProblem("");
    setIsOpen(false);
  }

  function findMe() {
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        // Two decimals is about a kilometre, which is close enough for a distance filter.
        onChange({
          city: null,
          state: null,
          lat: Number(coords.latitude.toFixed(2)),
          lon: Number(coords.longitude.toFixed(2)),
        });
        setProblem("");
        setIsOpen(false);
      },
      () => setProblem("Your location is not available. Allow it in the browser, or type a city."),
      { maximumAge: 600_000, timeout: 10_000 },
    );
  }

  const near = `Within ${filters.km} km of ${filters.city ?? "you"}`;
  const where = filters.state ? `In ${filters.state}` : near;
  const label = isSet ? where + (filters.or_remote ? ", or remote" : "") : "Place";
  return (
    <div
      className={styles.filter}
      data-set={isSet || undefined}
      style={{ "--order": order } as CSSProperties}
    >
      <Popover
        label="Place"
        width={300}
        padding={4}
        isOpen={isOpen}
        onOpenChange={setIsOpen}
        presentation="adaptive"
        content={
          <div className={styles.place}>
            <label>
              City or state
              <input
                list={listId}
                value={place}
                placeholder="All of India"
                onChange={(event) => setPlace(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key !== "Enter") return;
                  // Focus goes back to the button that opened this, and the same key press would open it again.
                  event.preventDefault();
                  void apply();
                }}
              />
              <datalist id={listId}>
                {[...Object.keys(places?.cities ?? {}), ...(places?.states ?? [])].map((name) => (
                  <option key={name} value={name} />
                ))}
              </datalist>
            </label>
            <label>
              Distance
              <select value={filters.km} onChange={(event) => onChange({ km: Number(event.target.value) })}>
                {[...new Set([...DISTANCES, filters.km])]
                  .sort((a, b) => a - b)
                  .map((km) => (
                    <option key={km} value={km}>
                      Within {km} km
                    </option>
                  ))}
              </select>
            </label>
            {isSet && filters.workplace === null && (
              <label className={styles.check}>
                <input
                  type="checkbox"
                  checked={filters.or_remote}
                  onChange={(event) => onChange({ or_remote: event.target.checked })}
                />
                Include remote openings
              </label>
            )}
            {problem && <p role="alert">{problem}</p>}
            <Button label="Show openings here" variant="primary" onClick={apply} />
            <Button
              label="Use my location"
              variant="ghost"
              icon={<LocateFixed size={16} />}
              onClick={findMe}
            />
          </div>
        }
      >
        <button type="button" className={styles.trigger}>
          {label}
          <ChevronDown size={16} aria-hidden="true" />
        </button>
      </Popover>
      {isSet && (
        <button
          type="button"
          className={styles.clear}
          aria-label="Clear place"
          onClick={() =>
            onChange({ city: null, state: null, lat: null, lon: null, km: NO_FILTERS.km, or_remote: false })
          }
        >
          <X size={16} aria-hidden="true" />
        </button>
      )}
    </div>
  );
}

type Props = {
  filters: Filters;
  topics: Option[];
  /** Changes each time a sentence is understood, which replays the outline on the filters it set. */
  settled: number;
  onChange: Change;
  onClear: () => void;
};

export function FilterBar({ filters, topics, settled, onChange, onClear }: Props) {
  const [showMore, setShowMore] = useState(false);
  const pay = filters.min_pay !== null ? String(filters.min_pay) : filters.paid ? "paid" : null;
  const text = [filters.words, ...filters.skills].filter(Boolean);
  const isAnySet =
    JSON.stringify({ ...filters, sort: "", km: 0 }) !== JSON.stringify({ ...NO_FILTERS, sort: "", km: 0 });

  return (
    <fieldset key={settled} className={styles.bar} data-settling={settled > 0 || undefined}>
      <legend className="visually-hidden">Filters</legend>
      <Choice
        label="Type"
        order={0}
        options={KINDS}
        value={filters.kind}
        onChange={(kind) => onChange({ kind: kind as Filters["kind"] })}
      />
      <Choice
        label="Field"
        order={1}
        options={topics}
        value={filters.topic}
        onChange={(topic) => onChange({ topic })}
      />
      <PlaceFilter filters={filters} onChange={onChange} order={2} />
      <Choice
        label="Pay"
        order={3}
        options={withCurrent(PAY, pay, `₹${filters.min_pay?.toLocaleString("en-IN")} a month or more`)}
        value={pay}
        onChange={(value) =>
          onChange({ paid: value !== null, min_pay: value && value !== "paid" ? Number(value) : null })
        }
      />
      <Choice
        label="Posted"
        order={4}
        options={withCurrent(
          POSTED,
          filters.posted_within_days?.toString() ?? null,
          `Last ${filters.posted_within_days} days`,
        )}
        value={filters.posted_within_days?.toString() ?? null}
        onChange={(value) => onChange({ posted_within_days: value ? Number(value) : null })}
      />
      {(showMore || filters.workplace !== null) && (
        <Choice
          label="Way of working"
          order={5}
          options={WORKPLACES}
          value={filters.workplace}
          onChange={(value) => onChange({ workplace: value as Filters["workplace"], or_remote: false })}
        />
      )}
      {(showMore || filters.level !== null) && (
        <Choice
          label="Experience"
          order={6}
          options={LEVELS}
          value={filters.level}
          onChange={(value) => onChange({ level: value as Filters["level"] })}
        />
      )}
      {(showMore || filters.max_months !== null) && (
        <Choice
          label="Length"
          order={7}
          options={withCurrent(
            DURATIONS,
            filters.max_months?.toString() ?? null,
            `Up to ${filters.max_months} months`,
          )}
          value={filters.max_months?.toString() ?? null}
          onChange={(value) => onChange({ max_months: value ? Number(value) : null })}
        />
      )}
      {(showMore || filters.start_month !== null) && (
        <Choice
          label="Starts"
          order={8}
          options={withCurrent(
            nextMonths(),
            filters.start_month,
            `Starts ${formatMonth(filters.start_month)}`,
          )}
          value={filters.start_month}
          onChange={(value) => onChange({ start_month: value })}
        />
      )}
      {(showMore || filters.graduation_year !== null) && (
        <Choice
          label="Finishing college"
          order={9}
          options={withCurrent(
            graduationYears(),
            filters.graduation_year?.toString() ?? null,
            `Finishing in ${filters.graduation_year}`,
          )}
          value={filters.graduation_year?.toString() ?? null}
          onChange={(value) => onChange({ graduation_year: value ? Number(value) : null })}
        />
      )}
      {text.map((word) => (
        <button
          key={word}
          type="button"
          className={styles.word}
          aria-label={`Remove “${word}”`}
          onClick={() =>
            onChange({
              words: filters.words === word ? "" : filters.words,
              skills: filters.skills.filter((skill) => skill !== word),
            })
          }
        >
          “{word}” <X size={16} aria-hidden="true" />
        </button>
      ))}
      <Button
        label={showMore ? "Fewer filters" : "More filters"}
        variant="ghost"
        size="lg"
        onClick={() => setShowMore(!showMore)}
      />
      {isAnySet && <Button label="Clear all" variant="ghost" size="lg" onClick={onClear} />}
    </fieldset>
  );
}
