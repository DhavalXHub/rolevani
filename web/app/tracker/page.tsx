import type { Metadata } from "next";
import { TrackerView } from "@/components/TrackerView";

export const metadata: Metadata = { title: "Tracker", robots: { index: false } };

export default function TrackerPage() {
  return <TrackerView />;
}
