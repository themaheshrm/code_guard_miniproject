import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// changeOrigin: false keeps the browser's Host header, so the API's same-origin check (CSRF guard in app/main.py)
// accepts the dev UI on whatever port Vite picks (5173, 5174, ...).
const apiProxy = { "/api": { target: process.env.VITE_PROXY_TARGET || "http://127.0.0.1:8000", changeOrigin: false } };

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, host: "127.0.0.1", proxy: apiProxy },
  preview: { port: 4173, proxy: apiProxy },
  worker: { format: "es" },
  build: {
    chunkSizeWarningLimit: 4000,
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes("node_modules")) {
            if (id.includes("d3-") || id.includes("victory-vendor")) return "vendor-d3";
            if (id.includes("recharts")) return "vendor-recharts";
            if (id.includes("lucide-react")) return "vendor-icons";
            if (id.includes("react") || id.includes("scheduler")) return "vendor-react";
          }
        },
      },
    },
  },
});
