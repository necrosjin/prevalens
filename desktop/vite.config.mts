import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// During UI development the Python backend runs separately:
//   .venv\Scripts\python.exe -m thesis_studio.server --port 8765 --dev-token dev --no-static
export default defineConfig({
  plugins: [react()],
  base: "/",
  build: { outDir: "dist", emptyOutDir: true, sourcemap: false },
  server: {
    port: 5173,
    strictPort: true,
    proxy: { "/api": "http://127.0.0.1:8765" },
  },
});
