import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { bootstrapTheme, captureGlobalErrors, configureDebugLog, configureTollbooth } from "@tollbooth-dpyc/web";
import { ErrorBoundary } from "@tollbooth-dpyc/web/react";
import App from "./App.tsx";
import { registerHomeData } from "./i18n/index.ts";
import "./index.css";

configureTollbooth({
  slug: "homedata",
  appName: "HomeData",
  mcpUrl: (import.meta.env.VITE_MCP_URL as string) || "/mcp",
  operatorUrl: "https://homedata-mcp.fastmcp.app",
  // Free, and take no npub: a stranger reading Status sends none, and the
  // signed-in owner's npub would fail reader_identity's strict signature.
  extraBootstrapTools: ["agent_status", "reader_identity"],
  quietTools: ["check_balance"],
});

configureDebugLog({ persist: true });
captureGlobalErrors();
bootstrapTheme("dark");
void registerHomeData();

const crash = {
  root: "flex min-h-dvh flex-col items-center justify-center gap-4 p-6 text-center",
  title: "text-xl font-semibold",
  message: "max-w-md text-sm text-[var(--tb-muted)]",
  detail: "max-h-48 w-full max-w-md overflow-auto rounded-lg bg-[var(--tb-surface-2)] p-3 text-left font-mono text-xs",
  actions: "flex flex-wrap justify-center gap-2",
  chip: "chip",
};

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ErrorBoundary classNames={crash}>
      <App />
    </ErrorBoundary>
  </StrictMode>,
);
