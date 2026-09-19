import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// In docker compose the API is reachable at http://api:8000; locally at http://localhost:8000.
const apiTarget = process.env.VITE_API_PROXY_TARGET ?? "http://localhost:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { "/api": { target: apiTarget, changeOrigin: true } },
  },
});
