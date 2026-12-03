import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development the API runs separately (python3 backend/app.py); /api is proxied to it.
export default defineConfig({
  plugins: [react()],
  server: { proxy: { "/api": "http://127.0.0.1:5000" } },
  test: { environment: "node" },
});
