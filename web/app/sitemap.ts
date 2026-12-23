import type { MetadataRoute } from "next";

const SITE = "https://rolevani.vercel.app";

export default function sitemap(): MetadataRoute.Sitemap {
  return ["", "/privacy", "/extension"].map((path) => ({ url: SITE + path }));
}
