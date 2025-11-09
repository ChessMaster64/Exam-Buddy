import type { NextConfig } from "next";

/** @type {import('next').NextConfig} */
const nextConfig = {
  output: 'export',
  images: { unoptimized: true },
  turbopack: {
    root: __dirname, // force correct project root
  },
};

module.exports = nextConfig;

export default nextConfig;
