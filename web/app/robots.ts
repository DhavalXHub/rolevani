import type { MetadataRoute } from "next";

export default function robots(): MetadataRoute.Robots {
  return {
    rules: {
      userAgent: "*",
      allow: "/",
      disallow: ["/api/", "/admin", "/apply", "/interested", "/profile", "/tracker"],
    },
    sitemap: "https://rolevani.vercel.app/sitemap.xml",
  };
}
