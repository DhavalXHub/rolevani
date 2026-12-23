import { SearchView } from "@/components/SearchView";
import type { SearchReply } from "@/lib/types";

const MOST_WAIT_MS = 1500;

/** The newest openings, or nothing when the API is slow, in which case the browser asks for them itself. */
async function newest(): Promise<SearchReply | null> {
  const origin = process.env.BETTER_AUTH_URL ?? `https://${process.env.VERCEL_URL}`;
  try {
    const reply = await fetch(`${origin}/api/py/listings/first`, {
      signal: AbortSignal.timeout(MOST_WAIT_MS),
      cache: "no-store",
    });
    return reply.ok ? await reply.json() : null;
  } catch {
    return null;
  }
}

export default async function SearchPage({ searchParams }: PageProps<"/">) {
  const isPlain = Object.keys(await searchParams).length === 0;
  return <SearchView first={isPlain ? await newest() : null} />;
}
