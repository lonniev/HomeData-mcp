import "@testing-library/jest-dom/vitest";
import { configureTollbooth } from "@tollbooth-dpyc/web";

/** Node 26's test runner can leave `localStorage` unset; the pages remember a home there. */
if (typeof globalThis.localStorage === "undefined") {
  const store = new Map<string, string>();
  Object.defineProperty(globalThis, "localStorage", {
    value: {
      getItem: (key: string) => store.get(key) ?? null,
      setItem: (key: string, value: string) => {
        store.set(key, String(value));
      },
      removeItem: (key: string) => {
        store.delete(key);
      },
      clear: () => {
        store.clear();
      },
      key: (index: number) => [...store.keys()][index] ?? null,
      get length() {
        return store.size;
      },
    },
  });
}

configureTollbooth({ slug: "homedata", appName: "HomeData", mcpUrl: "/mcp" });
