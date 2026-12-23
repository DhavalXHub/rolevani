"use client";

import { Button } from "@astryxdesign/core/Button";
import { CheckboxInput } from "@astryxdesign/core/CheckboxInput";
import { Selector } from "@astryxdesign/core/Selector";
import { TextArea } from "@astryxdesign/core/TextArea";
import { TextInput } from "@astryxdesign/core/TextInput";
import { type FormEvent, type RefObject, useEffect, useState } from "react";
import type { Facts } from "@/lib/account";
import styles from "./ProfileView.module.css";

type Field = { name: string; label: string; isLong?: boolean; isNumber?: boolean };
type Entry = Record<string, string | number | null>;
type ListName = "studies" | "work" | "projects";

const LISTS: { name: ListName; title: string; add: string; fields: Field[] }[] = [
  {
    name: "studies",
    title: "Education",
    add: "Add education",
    fields: [
      { name: "course", label: "Course" },
      { name: "school", label: "College or school" },
      { name: "end_year", label: "Year of finishing", isNumber: true },
      { name: "result", label: "Result" },
    ],
  },
  {
    name: "work",
    title: "Work and internships",
    add: "Add work",
    fields: [
      { name: "role", label: "Role" },
      { name: "organisation", label: "Organisation" },
      { name: "dates", label: "Dates" },
      { name: "details", label: "What you did", isLong: true },
    ],
  },
  {
    name: "projects",
    title: "Projects",
    add: "Add project",
    fields: [
      { name: "name", label: "Name" },
      { name: "link", label: "Link" },
      { name: "details", label: "What it does and how you built it", isLong: true },
    ],
  },
];
const LEVELS = [
  { value: "student", label: "Student" },
  { value: "fresher", label: "Fresher" },
  { value: "experienced", label: "Experienced" },
];
const NAMES = {
  full_name: "Full name",
  email: "Email",
  phone: "Phone",
  city: "City",
  linkedin: "LinkedIn link",
  github: "GitHub link",
  website: "Website link",
  available_from: "Available from",
} as const;

/** Empty means not given. Anything else that is not a number becomes NaN, which stops the form from saving. */
const toNumber = (text: string) => (text.trim() === "" ? null : Number(text));

type NumberProps = {
  label: string;
  inputMode: "decimal" | "numeric";
  value: number | null;
  onChange: (value: number | null) => void;
};

/** Keeps the text as it was typed, so that "1." can become "1.5". */
function NumberInput({ label, inputMode, value, onChange }: NumberProps) {
  const [text, setText] = useState(value?.toString() ?? "");
  return (
    <TextInput
      label={label}
      size="lg"
      inputMode={inputMode}
      value={text}
      onChange={(typed) => {
        setText(typed);
        onChange(toNumber(typed));
      }}
    />
  );
}

type Props = {
  facts: Facts;
  isConfirmed: boolean;
  /** Always holds what is typed, saved or not. */
  typed: RefObject<Facts | null>;
  /** Returns what is wrong, or nothing when it was saved. */
  onSave: (facts: Facts) => Promise<string>;
};

export function ProfileForm({ facts: initial, isConfirmed, typed, onSave }: Props) {
  const [facts, setFacts] = useState(initial);
  const [skills, setSkills] = useState(initial.skills.join(", "));
  const [isSaving, setIsSaving] = useState(false);
  const [problem, setProblem] = useState("");
  const set = (change: Partial<Facts>) => setFacts({ ...facts, ...change });
  const entriesOf = (name: ListName) => facts[name] as unknown as Entry[];
  const setEntries = (name: ListName, entries: Entry[]) =>
    set({ [name]: entries } as unknown as Partial<Facts>);

  function collect(): Facts {
    const list = skills
      .split(/[,\n]/)
      .map((skill) => skill.trim())
      .filter(Boolean);
    return { ...facts, skills: [...new Set(list)] };
  }
  useEffect(() => {
    typed.current = collect();
  });

  async function submit(event: FormEvent) {
    event.preventDefault();
    const numbers = [facts.years_of_experience, ...entriesOf("studies").map((study) => study.end_year)];
    if (numbers.some(Number.isNaN)) {
      setProblem("Write years as numbers, such as 1.5 for experience or 2027 for finishing.");
      return;
    }
    setProblem("");
    setIsSaving(true);
    setProblem(await onSave(collect()));
    setIsSaving(false);
  }

  return (
    <form onSubmit={submit} className={styles.group}>
      <section className={styles.section}>
        <h2>Your details</h2>
        <div className={styles.fields}>
          {(Object.keys(NAMES) as (keyof typeof NAMES)[]).map((name) => (
            <TextInput
              key={name}
              label={NAMES[name]}
              size="lg"
              value={facts[name]}
              onChange={(value) => set({ [name]: value })}
            />
          ))}
          <Selector
            label="You are"
            size="lg"
            options={LEVELS}
            value={facts.level ?? undefined}
            onChange={(level) => set({ level: level as Facts["level"] })}
          />
          <NumberInput
            label="Years of work experience"
            inputMode="decimal"
            value={facts.years_of_experience}
            onChange={(years_of_experience) => set({ years_of_experience })}
          />
          <div className={styles.wide}>
            <TextArea
              label="Skills"
              description="Separate them with commas. List only what you can talk about in an interview."
              rows={3}
              value={skills}
              onChange={setSkills}
            />
          </div>
        </div>
        <CheckboxInput
          label="I want paid work only"
          value={facts.wants_paid_only}
          onChange={(wants_paid_only) => set({ wants_paid_only })}
        />
      </section>
      {LISTS.map(({ name, title, add, fields }) => (
        <section key={name} className={styles.section}>
          <h2>{title}</h2>
          {entriesOf(name).map((entry, index) => (
            // Entries have no identity of their own. With their number in the key, removing one draws the rest afresh.
            <fieldset
              // biome-ignore lint/suspicious/noArrayIndexKey: see above
              key={`${entriesOf(name).length}-${index}`}
              className={`${styles.group} ${styles.entry}`}
            >
              <legend className="visually-hidden">
                {title} {index + 1}
              </legend>
              <div className={styles.fields}>
                {fields.map((field) => {
                  const change = (value: string | number | null) =>
                    setEntries(
                      name,
                      entriesOf(name).map((other, at) =>
                        at === index ? { ...other, [field.name]: value } : other,
                      ),
                    );
                  if (field.isNumber)
                    return (
                      <NumberInput
                        key={field.name}
                        label={field.label}
                        inputMode="numeric"
                        value={entry[field.name] as number | null}
                        onChange={change}
                      />
                    );
                  const value = String(entry[field.name] ?? "");
                  return field.isLong ? (
                    <div key={field.name} className={styles.wide}>
                      <TextArea label={field.label} rows={3} value={value} onChange={change} />
                    </div>
                  ) : (
                    <TextInput
                      key={field.name}
                      label={field.label}
                      size="lg"
                      value={value}
                      onChange={change}
                    />
                  );
                })}
              </div>
              <Button
                label="Remove"
                variant="ghost"
                onClick={() =>
                  setEntries(
                    name,
                    entriesOf(name).filter((_, at) => at !== index),
                  )
                }
              />
            </fieldset>
          ))}
          <Button
            label={add}
            size="lg"
            onClick={() =>
              setEntries(name, [
                ...entriesOf(name),
                Object.fromEntries(fields.map((field) => [field.name, field.isNumber ? null : ""])),
              ])
            }
          />
        </section>
      ))}
      <div className={styles.row}>
        <Button
          label={isConfirmed ? "Save and confirm again" : "Everything here is correct"}
          type="submit"
          variant="primary"
          size="lg"
          isLoading={isSaving}
        />
        {problem ? (
          <p role="alert">{problem}</p>
        ) : (
          <p>
            {isConfirmed
              ? "Confirmed. Save again after a change."
              : "Only details you confirm are used in drafts."}
          </p>
        )}
      </div>
    </form>
  );
}
