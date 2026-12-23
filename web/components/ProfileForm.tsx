"use client";

import { Button } from "@astryxdesign/core/Button";
import { CheckboxInput } from "@astryxdesign/core/CheckboxInput";
import { Selector } from "@astryxdesign/core/Selector";
import { TextArea } from "@astryxdesign/core/TextArea";
import { TextInput } from "@astryxdesign/core/TextInput";
import { type FormEvent, useState } from "react";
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

const toNumber = (text: string) => (text.trim() === "" || Number.isNaN(Number(text)) ? null : Number(text));

type Props = { facts: Facts; isConfirmed: boolean; onSave: (facts: Facts) => Promise<void> };

export function ProfileForm({ facts: initial, isConfirmed, onSave }: Props) {
  const [facts, setFacts] = useState(initial);
  const [skills, setSkills] = useState(initial.skills.join(", "));
  const [isSaving, setIsSaving] = useState(false);
  const set = (change: Partial<Facts>) => setFacts({ ...facts, ...change });
  const entriesOf = (name: ListName) => facts[name] as unknown as Entry[];
  const setEntries = (name: ListName, entries: Entry[]) =>
    set({ [name]: entries } as unknown as Partial<Facts>);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setIsSaving(true);
    const list = skills
      .split(/[,\n]/)
      .map((skill) => skill.trim())
      .filter(Boolean);
    await onSave({ ...facts, skills: [...new Set(list)] });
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
          <TextInput
            label="Years of work experience"
            size="lg"
            inputMode="decimal"
            value={facts.years_of_experience?.toString() ?? ""}
            onChange={(value) => set({ years_of_experience: toNumber(value) })}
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
            // Entries have no other identity, and are only added at the end or removed.
            // biome-ignore lint/suspicious/noArrayIndexKey: see above
            <fieldset key={index} className={`${styles.group} ${styles.entry}`}>
              <legend className="visually-hidden">
                {title} {index + 1}
              </legend>
              <div className={styles.fields}>
                {fields.map((field) => {
                  const change = (value: string) =>
                    setEntries(
                      name,
                      entriesOf(name).map((other, at) =>
                        at === index
                          ? { ...other, [field.name]: field.isNumber ? toNumber(value) : value }
                          : other,
                      ),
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
                      inputMode={field.isNumber ? "numeric" : "text"}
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
        <p>Only details you confirm are used in drafts.</p>
      </div>
    </form>
  );
}
