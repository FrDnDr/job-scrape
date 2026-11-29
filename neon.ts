import { defineConfig } from "@neon/config/v1";

export default defineConfig({
  // Declare your Neon services here
  preview: {
    realtime: {
      allowedOrigins: ["http://localhost:3000", "http://localhost:3011", "https://job-scrape-sandy.vercel.app"],
    },
  },
  auth: true,
  aiGateway: true,
  functions: {
    hello: {
      name: "CareerLens warehouse",
      source: "./hello.ts",
      env: { WAREHOUSE_FUNCTION_SECRET: { value: process.env.WAREHOUSE_FUNCTION_SECRET, required: true } },
    },
  },
  // Branch policy: per-branch tuning
  branch: (branch) => {
    if (branch.isDefault) {
      // Default branch: no overrides, uses project defaults
      return {};
    }
    if (!branch.exists) {
      // New non-default branches: auto-expire
      // Run `neon checkout <name>` to create a new branch with these settings
      return { ttl: "7d" };
    }
    // Existing branch: no changes
    return {};
  },
});
