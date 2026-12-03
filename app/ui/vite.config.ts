import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    // `npm run dev` next to `python -m app.server`
    proxy: { "/api": { target: "http://127.0.0.1:8800", ws: true, changeOrigin: true } },
  },
});
