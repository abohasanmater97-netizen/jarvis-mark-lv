import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwind from "@tailwindcss/vite";
export default defineConfig(({ mode }) => ({
  envDir: mode === "portable" ? false : undefined,
  base: "./",
  plugins: [react(), tailwind()],
  build: {
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [{ name: "validation", test: /node_modules[\\/]zod/ }],
        },
      },
    },
  },
}));
