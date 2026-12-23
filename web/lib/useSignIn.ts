"use client";

import { useState } from "react";
import { signIn } from "./authClient";

/** Start Google sign-in and come back to this exact page. */
export function useSignIn() {
  const [error, setError] = useState("");
  async function start() {
    setError("");
    const { error: problem } = await signIn(window.location.pathname + window.location.search);
    if (problem) setError("Google sign-in did not start. Try again in a minute.");
  }
  return { start, error };
}
