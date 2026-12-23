"use client";

import { Button } from "@astryxdesign/core/Button";
import { TextArea } from "@astryxdesign/core/TextArea";
import { TextInput } from "@astryxdesign/core/TextInput";
import { type FormEvent, useState } from "react";
import { type Application, savePasted } from "@/lib/account";
import { Problem } from "./AccountPage";
import styles from "./PasteListing.module.css";

const EMPTY = { title: "", company: "", text: "", link: "" };

export function PasteListing({ onSaved }: { onSaved: (application: Application) => void }) {
  const [listing, setListing] = useState(EMPTY);
  const [error, setError] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const set = (name: keyof typeof EMPTY) => (value: string) => setListing({ ...listing, [name]: value });

  async function save(event: FormEvent) {
    event.preventDefault();
    if (!listing.title.trim() || !listing.company.trim() || listing.text.trim().length < 20) {
      setError("Fill in the title, the company and the full text of the listing.");
      return;
    }
    setIsSaving(true);
    try {
      onSaved(await savePasted(listing));
      setListing(EMPTY);
      setError("");
    } catch (problem) {
      setError((problem as Error).message);
    }
    setIsSaving(false);
  }

  return (
    <form onSubmit={save} className={styles.form}>
      <p>
        Found something on another site? Paste it here to prepare your application. We never open the link.
      </p>
      <TextInput label="Title" value={listing.title} onChange={set("title")} size="lg" />
      <TextInput label="Company" value={listing.company} onChange={set("company")} size="lg" />
      <TextInput
        label="Link"
        isOptional
        type="url"
        value={listing.link}
        onChange={set("link")}
        placeholder="https://"
        size="lg"
      />
      <TextArea label="Text of the listing" rows={7} value={listing.text} onChange={set("text")} />
      <Problem>{error}</Problem>
      <Button label="Save listing" type="submit" variant="primary" size="lg" isLoading={isSaving} />
    </form>
  );
}
