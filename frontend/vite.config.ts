import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  optimizeDeps: { include: ["@mediapipe/tasks-vision"] },
  server: {
    port: 5173,
    proxy: {
      "/api/v1": "http://127.0.0.1:8000",
    },
  },
});
