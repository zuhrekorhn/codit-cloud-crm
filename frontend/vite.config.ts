import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// Tarayıcı tek adres görür, API istekleri Django'ya aktarılır. Canlıda bu işi Caddy yapar.
// 8001, çünkü 8000'i Codit AI kullanıyor.
const backend = "http://127.0.0.1:8001";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: { "/api": backend, "/_allauth": backend, "/admin": backend, "/static": backend },
  },
  test: { environment: "jsdom", globals: true },
});
