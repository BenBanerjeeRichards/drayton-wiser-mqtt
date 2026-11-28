import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// https://vite.dev/config/
export default defineConfig(({ command }) => ({
  plugins: [react()],
  base: command === "build" ? "/thermostat/" : "/",
  server: {
    proxy: {
      "/api": {
        target: "https://api.benbanerjeerichards.com/thermostat",
        changeOrigin: true,
      },
    },
  },
}));
