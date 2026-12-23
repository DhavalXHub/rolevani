import { betterAuth } from "better-auth";
import { nextCookies } from "better-auth/next-js";
import { Pool } from "pg";
import { sealToken } from "./sealToken";

export const GMAIL_SEND = "https://www.googleapis.com/auth/gmail.send";

// Password sign-in exists only for automated tests, on this computer or on a protected preview.
const isTestPlace =
  process.env.VERCEL_ENV === "preview" ||
  (!process.env.VERCEL && /^http:\/\/localhost(:|$)/.test(process.env.BETTER_AUTH_URL ?? ""));
export const isTestSignInOn = process.env.TEST_SIGN_IN === "on" && isTestPlace;

type Tokens = {
  accessToken?: string | null;
  refreshToken?: string | null;
  idToken?: string | null;
  scope?: string | null;
};

/** Keep only the Gmail refresh token, encrypted. Sign-in itself needs no stored token. */
function keepOnlyGmailToken(account: Tokens) {
  const canSend = account.scope?.includes(GMAIL_SEND);
  return {
    data: {
      ...account,
      accessToken: null,
      idToken: null,
      ...(account.refreshToken !== undefined && {
        refreshToken: canSend && account.refreshToken ? sealToken(account.refreshToken) : null,
      }),
    },
  };
}

export const auth = betterAuth({
  // A preview deployment has no fixed address, so it uses the one Vercel gives it.
  baseURL: process.env.BETTER_AUTH_URL ?? (process.env.VERCEL_URL && `https://${process.env.VERCEL_URL}`),
  secret: process.env.BETTER_AUTH_SECRET,
  database: new Pool({ connectionString: process.env.DATABASE_URL, max: 3 }),
  emailAndPassword: { enabled: isTestSignInOn },
  socialProviders: {
    google: {
      clientId: process.env.GOOGLE_CLIENT_ID ?? "",
      clientSecret: process.env.GOOGLE_CLIENT_SECRET ?? "",
      prompt: "select_account",
    },
  },
  account: { updateAccountOnSignIn: false },
  session: { expiresIn: 60 * 60 * 24 * 7, updateAge: 60 * 60 * 24 },
  advanced: { ipAddress: { ipAddressHeaders: ["x-vercel-forwarded-for", "x-forwarded-for"] } },
  rateLimit: { enabled: !isTestSignInOn, window: 60, max: 30 },
  telemetry: { enabled: false },
  databaseHooks: {
    // Keep only what the privacy page names: no photo, no address and no browser details.
    user: {
      create: {
        before: async (user) => ({
          data: { ...user, image: null, emailVerified: user.emailVerified || isTestSignInOn },
        }),
      },
    },
    session: {
      create: { before: async (session) => ({ data: { ...session, ipAddress: "", userAgent: "" } }) },
    },
    account: {
      create: { before: async (account) => keepOnlyGmailToken(account) },
      update: { before: async (account) => keepOnlyGmailToken(account) },
    },
  },
  plugins: [nextCookies()],
});
