import type { Metadata } from "next";
import { ApplyView } from "@/components/ApplyView";

export const metadata: Metadata = { title: "Apply", robots: { index: false } };

export default function ApplyPage() {
  return <ApplyView />;
}
