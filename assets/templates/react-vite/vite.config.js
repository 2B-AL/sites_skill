import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Bind to all interfaces on a fixed port so the Sites dev sandbox can route to
// it, and accept the gateway's proxy host header.
export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 3000,
    strictPort: true,
    allowedHosts: true,
  },
});
