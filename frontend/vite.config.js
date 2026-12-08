import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Vite runs on port 5173 and proxies /api and /socket.io to Flask on port 5000 locally
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://localhost:5000",
        changeOrigin: true,
      },
      "/socket.io": {
        target: "http://localhost:5000",
        ws: true,
        changeOrigin: true,
      },
    },
  },
});
