import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { resolve } from "node:path";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      // The web compiles the contracts TS source directly; the API uses the
      // compiled CJS build (packages/contracts/dist).
      "@semproj/contracts": resolve(__dirname, "../../packages/contracts/src/index.ts"),
    },
  },
  server: {
    host: "127.0.0.1",
    port: 4420,
    proxy: {
      // The web origin is the API origin from the CSRF point of view: same
      // browser origin, proxied to the API process.
      "/api": { target: "http://127.0.0.1:4421", changeOrigin: false },
    },
  },
});
