import "server-only";
import { createCipheriv, createHash, randomBytes } from "node:crypto";

/** Encrypt with AES-256-GCM. The API opens it with the same key; see api/rolevani/gmail.py. */
export function sealToken(token: string): string {
  const secret = process.env.TOKEN_ENCRYPTION_KEY;
  if (!secret) throw new Error("TOKEN_ENCRYPTION_KEY is not set");
  const nonce = randomBytes(12);
  const cipher = createCipheriv("aes-256-gcm", createHash("sha256").update(secret).digest(), nonce);
  return Buffer.concat([nonce, cipher.update(token, "utf8"), cipher.final(), cipher.getAuthTag()]).toString(
    "base64",
  );
}
