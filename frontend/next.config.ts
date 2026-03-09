import type { NextConfig } from "next";

const backendPort = process.env.BACKEND_PORT || "8000";

const nextConfig: NextConfig = {
  allowedDevOrigins: ["*.janeway.LACE.dev", "*.LACE.dev", "*.repl.co", "127.0.0.1"],
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `http://0.0.0.0:${backendPort}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;
