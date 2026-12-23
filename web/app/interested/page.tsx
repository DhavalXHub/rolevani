import type { Metadata } from "next";
import { InterestedView } from "@/components/InterestedView";

export const metadata: Metadata = { title: "Interested", robots: { index: false } };

export default function InterestedPage() {
  return <InterestedView />;
}
