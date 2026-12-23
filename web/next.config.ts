import type { NextConfig } from "next";

// On Vercel the two services share one address. Locally, Next.js passes API calls to uvicorn.
const localApi = process.env.LOCAL_API_ORIGIN;

const securityHeaders = [
  { key: "Strict-Transport-Security", value: "max-age=63072000; includeSubDomains; preload" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  {
    key: "Permissions-Policy",
    value: "camera=(), geolocation=(self), microphone=(self), payment=(), usb=()",
  },
  { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
  { key: "Cross-Origin-Resource-Policy", value: "same-origin" },
];

const config: NextConfig = {
  poweredByHeader: false,
  headers: async () => [{ source: "/:path*", headers: securityHeaders }],
  rewrites: async () =>
    localApi ? [{ source: "/api/py/:path*", destination: `${localApi}/api/py/:path*` }] : [],
};

export default config;
