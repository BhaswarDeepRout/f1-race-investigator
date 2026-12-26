/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  base: "/f1-race-investigator/",
  plugins: [react()],
  test: { environment: "node" },
});
