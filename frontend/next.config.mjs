import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";

for (const name of [".env", ".env.local"]) {
  const path = new URL(`../${name}`, import.meta.url);
  if (existsSync(path)) process.loadEnvFile(path);
}

/** @type {import('next').NextConfig} */
const nextConfig = {
  turbopack: { root: fileURLToPath(new URL(".", import.meta.url)) },
};

export default nextConfig;
