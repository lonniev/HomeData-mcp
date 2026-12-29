import { beforeEach, describe, expect, it, vi } from "vitest";

const callTool = vi.fn();

vi.mock("@tollbooth-dpyc/web", async (real) => ({
  ...(await real<object>()),
  callTool: (...args: unknown[]) => callTool(...args),
  checkPrice: vi.fn(),
  redact: (text: string) => text,
}));

const { liveSnapshot, ToolRefusal } = await import("./mcp.ts");

beforeEach(() => {
  callTool.mockReset();
});

describe("liveSnapshot refusals", () => {
  it("keeps app_timeout on the thrown refusal so the Home page can map it", async () => {
    callTool.mockResolvedValue({
      success: false,
      error_code: "app_timeout",
      error: "the HomeData app did not answer; is the HomeData app running and is this reader on its allowlist?",
    });
    await expect(liveSnapshot("npub1agent")).rejects.toMatchObject({
      name: "ToolRefusal",
      error_code: "app_timeout",
    });
    await expect(liveSnapshot("npub1agent")).rejects.toBeInstanceOf(ToolRefusal);
  });
});
