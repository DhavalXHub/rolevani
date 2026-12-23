"use client";

import { Button } from "@astryxdesign/core/Button";
import { useState } from "react";
import { saveListing } from "@/lib/account";
import { signIn } from "@/lib/authClient";
import type { ListingDetail } from "@/lib/types";
import { useMe } from "@/lib/useMe";

export function SaveButton({ listing }: { listing: ListingDetail }) {
  const { me } = useMe();
  const [savedId, setSavedId] = useState<number | null>(null);
  const [error, setError] = useState("");

  if (me?.signed_in === false) {
    return (
      <Button
        label="Sign in to save"
        size="lg"
        onClick={() => signIn(window.location.pathname + window.location.search)}
      />
    );
  }
  if (savedId) return <Button label="Saved. Prepare it" size="lg" href={`/apply?id=${savedId}`} />;

  async function save() {
    try {
      const { id } = await saveListing(listing.id);
      setSavedId(id);
      setError("");
    } catch (problem) {
      setError((problem as Error).message);
    }
  }

  return (
    <>
      <Button label="Save" size="lg" isDisabled={me === null} clickAction={save} />
      {error && <p role="alert">{error}</p>}
    </>
  );
}
