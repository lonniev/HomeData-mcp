import { defineConfig, type ProxyOptions } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { execSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { agentGuide } from "@tollbooth-dpyc/web/agent-guide";

const pkg = JSON.parse(readFileSync(new URL("./package.json", import.meta.url), "utf8")) as { version: string };
const OPERATOR = "https://homedata-mcp.fastmcp.app";

function resolveCommit(): string {
  if (process.env.CF_PAGES_COMMIT_SHA) return process.env.CF_PAGES_COMMIT_SHA.slice(0, 7);
  if (process.env.COMMIT_SHA) return process.env.COMMIT_SHA.slice(0, 7);
  try {
    return execSync("git rev-parse --short HEAD", { stdio: ["ignore", "pipe", "ignore"] }).toString().trim();
  } catch {
    return "dev";
  }
}

// `npm run dev` and `npm run preview` reach the operator the way the Pages
// proxy does in production: same path, an anonymous bearer when none is sent.
const mcpProxy: Record<string, ProxyOptions> = {
  "/mcp": {
    target: OPERATOR,
    changeOrigin: true,
    configure: (proxy) =>
      proxy.on("proxyReq", (req) => {
        if (!req.getHeader("authorization")) req.setHeader("authorization", "Bearer anonymous");
      }),
  },
};

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    agentGuide({
      name: "HomeData",
      summary: "The sensors of an Apple Home, read from encrypted Nostr snapshots its HomeData app publishes.",
      site: "https://homedata.tollbooth-dpyc.com",
      mcpUrl: `${OPERATOR}/mcp`,
      toolPrefix: "homedata",
      source: "https://github.com/lonniev/HomeData-mcp",
      registryName: "com.tollbooth-dpyc/homedata-mcp",
      body: "agent-guide.md",
      links: [{ label: "The HomeData app and its event spec", url: "https://github.com/lonniev/HomeData-agent" }],
    }),
  ],
  define: {
    __APP_VERSION__: JSON.stringify(pkg.version),
    __BUILD_COMMIT__: JSON.stringify(resolveCommit()),
  },
  server: { proxy: mcpProxy },
  preview: { proxy: mcpProxy },
  build: { outDir: "dist" },
});
