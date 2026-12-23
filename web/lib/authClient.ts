"use client";

import { createAuthClient } from "better-auth/react";

export const authClient = createAuthClient();

export const signIn = (returnTo: string) =>
  authClient.signIn.social({ provider: "google", callbackURL: returnTo });

/** Ask Google for permission to send mail, and nothing else. */
export const connectGmail = (returnTo: string) =>
  authClient.linkSocial({
    provider: "google",
    scopes: ["https://www.googleapis.com/auth/gmail.send"],
    callbackURL: returnTo,
    // Without these Google gives a permission that ends within the hour and cannot be renewed.
    additionalParams: { access_type: "offline", prompt: "consent" },
  });
