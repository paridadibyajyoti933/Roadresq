import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// /api is proxied to the FastAPI backend, so the browser sees one origin (SSE included).
export default defineConfig({
  plugins: [react()],
  // maplibre-gl loads its worker module by relative URL; pre-bundling breaks that path.
  optimizeDeps: { exclude: ["maplibre-gl"] },
  server: { port: 5173, proxy: { "/api": { target: "http://127.0.0.1:8000", changeOrigin: false } } },
});
