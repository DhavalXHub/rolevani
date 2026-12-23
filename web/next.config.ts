import type { NextConfig } from "next";

// On Vercel the two services share one address. Locally, Next.js passes API calls to uvicorn.
const localApi = process.env.LOCAL_API_ORIGIN;

const config: NextConfig = {
  poweredByHeader: false,
  rewrites: async () =>
    localApi ? [{ source: "/api/py/:path*", destination: `${localApi}/api/py/:path*` }] : [],
};

export default config;
