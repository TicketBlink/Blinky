import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  poweredByHeader: false,
  reactStrictMode: true,
  // Desktop builds load the UI from bundled static files, not a Next.js server.
  output: "export",
};

export default nextConfig;
