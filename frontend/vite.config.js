import { defineConfig } from "vite";

const proxy = Object.fromEntries(
  ["/api/", "/login", "/logout", "/admin", "/team", "/static/"].map((path) => [
    path,
    "http://127.0.0.1:5000",
  ]),
);
const local = { proxy, host: "127.0.0.1", strictPort: true };
export default defineConfig({ server: local, preview: local });
