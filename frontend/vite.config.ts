import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      "/api/v1/reports/": "http://127.0.0.1:8001",
      "/api/v1/": "http://127.0.0.1:8000",
    },
  },
});
