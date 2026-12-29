import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

const now = Math.floor(Date.now() / 1000);
const agentStatus = vi.fn();
const readAgentPublic = vi.fn();
const nip05Names = vi.fn();

vi.mock("../lib/mcp.ts", () => ({ agentStatus: (a: string) => agentStatus(a) }));
vi.mock("../lib/nostr.ts", () => ({ readAgentPublic: (a: string) => readAgentPublic(a) }));
vi.mock("@tollbooth-dpyc/web", async (real) => ({ ...(await real<object>()), nip05Names: (...a: unknown[]) => nip05Names(...a) }));
vi.mock("@tollbooth-dpyc/web/react", async (real) => ({
  ...(await real<object>()),
  useAppShell: () => ({ session: { signedIn: false } }),
}));

const { default: Status } = await import("./Status.tsx");
const { registerHomeData } = await import("../i18n/index.ts");
await registerHomeData();
const { DEFAULT_AGENT } = await import("../lib/agent.ts");

beforeEach(() => {
  vi.useRealTimers();
  agentStatus.mockReset().mockResolvedValue({
    relays: ["wss://relay.tollbooth-dpyc.org", "wss://relay.primal.net", "wss://offchain.pub"],
    snapshots: 3,
    times: [now - 120, now - 420, now - 720],
    typical_gap_seconds: 300,
    newest_at: new Date((now - 120) * 1000).toISOString(),
    oldest_at: new Date((now - 720) * 1000).toISOString(),
    newest_on: ["wss://relay.primal.net", "wss://offchain.pub"],
  });
  readAgentPublic.mockReset().mockResolvedValue({
    profile: { name: "HomeData agent", about: "", picture: "", nip05: "home-data-agent@tollbooth-dpyc.org" },
    relays: [],
  });
  nip05Names.mockReset().mockResolvedValue(true);
});

describe("Status", () => {
  it("reads once, and shows the agent publishing with its relays ticked", async () => {
    const { container } = render(<MemoryRouter><Status /></MemoryRouter>);
    expect(await screen.findByText("Publishing")).toBeInTheDocument();
    expect(screen.getByText("HomeData agent")).toBeInTheDocument();
    expect(screen.getByText("home-data-agent@tollbooth-dpyc.org")).toBeInTheDocument();
    expect(screen.getByText("Every 5 minutes")).toBeInTheDocument();
    expect(screen.getAllByLabelText("Holds the newest snapshot")).toHaveLength(2);
    expect(screen.getAllByLabelText("Did not return the newest snapshot")).toHaveLength(1);
    expect(container.querySelector(".pulse-live")).not.toBeNull();
    expect(agentStatus).toHaveBeenCalledTimes(1);
    expect(agentStatus).toHaveBeenCalledWith(DEFAULT_AGENT);
    expect(nip05Names).toHaveBeenCalledWith("home-data-agent@tollbooth-dpyc.org", DEFAULT_AGENT);
  });

  it("never polls: no second call without Refresh", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    render(<MemoryRouter><Status /></MemoryRouter>);
    await waitFor(() => expect(agentStatus).toHaveBeenCalledTimes(1));
    await vi.advanceTimersByTimeAsync(10 * 60 * 1000);
    expect(agentStatus).toHaveBeenCalledTimes(1);
  });

  it("goes red when the agent has gone quiet, and says so when it has no relay list", async () => {
    agentStatus.mockResolvedValue({ relays: [], snapshots: 0, times: [], note: "no relay list" });
    const { container } = render(<MemoryRouter><Status /></MemoryRouter>);
    expect(await screen.findByText("Silent")).toBeInTheDocument();
    expect(screen.getByText(/published no relay list/)).toBeInTheDocument();
    expect(container.querySelector(".pulse-silent")).not.toBeNull();
  });
});
