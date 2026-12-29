import "@testing-library/jest-dom/vitest";
import { configureTollbooth } from "@tollbooth-dpyc/web";

configureTollbooth({ slug: "homedata", appName: "HomeData", mcpUrl: "/mcp" });
