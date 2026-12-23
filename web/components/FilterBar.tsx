"use client";

import { Button } from "@astryxdesign/core/Button";
import { Popover } from "@astryxdesign/core/Popover";
import { Selector } from "@astryxdesign/core/Selector";
import { ChevronDown, LocateFixed, X } from "lucide-react";
import { type CSSProperties, useEffect, useId, useState } from "react";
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
  { value: "fresher", label: "Freshers" },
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

function PlaceFilter({ filters, onChange, order }: { filters: Filters; onChange: Change; order: number }) {
  const [isOpen, setIsOpen] = useState(false);
  const [city, setCity] = useState(filters.city ?? "");
  const [problem, setProblem] = useState("");
  const [cities, setCities] = useState<string[]>([]);
  const listId = useId();
  const isNearMe = filters.lat !== null;
  const isSet = filters.city !== null || isNearMe;

  useEffect(() => setCity(filters.city ?? ""), [filters.city]);
  useEffect(() => {
    if (isOpen && !cities.length) api<string[]>("/cities").then(setCities, () => setCities([]));
  }, [isOpen, cities.length]);

  function apply() {
    const known = cities.find((name) => name.toLowerCase() === city.trim().toLowerCase());
    if (city.trim() && !known) {
      setProblem("That city is not in our list. Try the nearest larger one.");
      return;
    }
    onChange({ city: known ?? null, lat: null, lon: null });
    setProblem("");
    setIsOpen(false);
  }

  function findMe() {
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        // Two decimals is about a kilometre, which is close enough for a distance filter.
        onChange({
          city: null,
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

  const label = isSet ? `Within ${filters.km} km of ${filters.city ?? "you"}` : "Place";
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
              City
              <input
                list={listId}
                value={city}
                placeholder="All of India"
                onChange={(event) => setCity(event.target.value)}
                onKeyDown={(event) => event.key === "Enter" && apply()}
              />
              <datalist id={listId}>
                {cities.map((name) => (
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
          onClick={() => onChange({ city: null, lat: null, lon: null, km: NO_FILTERS.km })}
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
  const hidden = [
    filters.workplace,
    filters.level,
    filters.max_months,
    filters.start_month,
    filters.graduation_year,
  ].filter((value) => value !== null).length;
  const [showMore, setShowMore] = useState(false);
  const isOpen = showMore || hidden > 0;
  const pay = filters.min_pay !== null ? String(filters.min_pay) : filters.paid ? "paid" : null;
  const text = [filters.words, ...filters.skills, filters.company].filter(Boolean);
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
      {isOpen && (
        <>
          <Choice
            label="Way of working"
            order={5}
            options={WORKPLACES}
            value={filters.workplace}
            onChange={(value) => onChange({ workplace: value as Filters["workplace"] })}
          />
          <Choice
            label="Experience"
            order={6}
            options={LEVELS}
            value={filters.level}
            onChange={(value) => onChange({ level: value as Filters["level"] })}
          />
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
        </>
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
              company: filters.company === word ? "" : filters.company,
              skills: filters.skills.filter((skill) => skill !== word),
            })
          }
        >
          “{word}” <X size={16} aria-hidden="true" />
        </button>
      ))}
      {hidden === 0 && (
        <Button
          label={showMore ? "Fewer filters" : "More filters"}
          variant="ghost"
          size="lg"
          onClick={() => setShowMore(!showMore)}
        />
      )}
      {isAnySet && <Button label="Clear all" variant="ghost" size="lg" onClick={onClear} />}
    </fieldset>
  );
}
