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
const TEST_AGENT = "npub1xunf43pukyqhp2lee67y9d77zgdxdccc85g42y659y27k6e9tkjs8q54v0";

beforeEach(() => {
  vi.useRealTimers();
  localStorage.setItem("homedata.lookup", TEST_AGENT);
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
  it("shows the quote scroller until the first read lands, then the live status", async () => {
    let release!: (value: unknown) => void;
    agentStatus.mockReturnValue(new Promise((resolve) => { release = resolve; }));
    render(<MemoryRouter><Status /></MemoryRouter>);
    expect(await screen.findByText("Reading the agent…")).toBeInTheDocument();
    expect(screen.getByRole("blockquote")).toBeInTheDocument();
    expect(screen.queryByText("Publishing")).not.toBeInTheDocument();
    release({
      relays: ["wss://relay.tollbooth-dpyc.org"],
      snapshots: 1,
      times: [now - 60],
      typical_gap_seconds: 300,
    });
    expect(await screen.findByText("Publishing")).toBeInTheDocument();
    expect(screen.queryByText("Reading the agent…")).not.toBeInTheDocument();
    expect(screen.queryByRole("blockquote")).not.toBeInTheDocument();
  });

  it("reads once, and shows the agent publishing with its relays ticked", async () => {
    const { container } = render(<MemoryRouter><Status /></MemoryRouter>);
    expect(await screen.findByText("Publishing")).toBeInTheDocument();
    expect(screen.getByText("HomeData agent")).toBeInTheDocument();
    expect(screen.getByText("home-data-agent@tollbooth-dpyc.org")).toBeInTheDocument();
    expect(screen.getByText("Every 5 minutes")).toBeInTheDocument();
    expect(screen.getAllByText("Holds the newest snapshot")).toHaveLength(2);
    expect(screen.getAllByText("Answered, without the newest snapshot")).toHaveLength(1);
    expect(container.querySelector(".pulse-live")).not.toBeNull();
    expect(agentStatus).toHaveBeenCalledTimes(1);
    expect(agentStatus).toHaveBeenCalledWith(TEST_AGENT);
    expect(nip05Names).toHaveBeenCalledWith("home-data-agent@tollbooth-dpyc.org", TEST_AGENT);
    // A visitor's lookup never carries where the agent runs.
    expect(screen.queryByText(/as of/)).not.toBeInTheDocument();
  });

  it("crosses a relay only when it refused or did not answer, and says why", async () => {
    const [a, b, c] = ["wss://relay-a.example", "wss://relay-b.example", "wss://relay-c.example"];
    agentStatus.mockResolvedValue({
      relays: [a, b, c],
      snapshots: 1,
      times: [now - 60],
      newest_on: [],
      relay_answers: {
        [a]: { state: "answered", reason: "" },
        [b]: { state: "refused", reason: "rate-limited: slow down" },
        [c]: { state: "unreachable", reason: "no answer within 7.5s" },
      },
    });
    render(<MemoryRouter><Status /></MemoryRouter>);
    expect(await screen.findByText("Answered, without the newest snapshot")).toBeInTheDocument();
    expect(screen.getByTitle("Refused the request: rate-limited: slow down")).toHaveTextContent("relay-b.example");
    expect(screen.getByTitle("Did not answer: no answer within 7.5s")).toHaveTextContent("relay-c.example");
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

  it("asks a signed-out visitor to name an agent, and does not assume one", async () => {
    localStorage.removeItem("homedata.lookup");
    render(<MemoryRouter><Status /></MemoryRouter>);
    expect(await screen.findByText(/Sign in to see your homes/)).toBeInTheDocument();
    expect(agentStatus).not.toHaveBeenCalled();
  });

  it("hands off to the error, not the scroller, when the service does not answer", async () => {
    agentStatus.mockRejectedValue(new Error("relays timed out"));
    render(<MemoryRouter><Status /></MemoryRouter>);
    expect(await screen.findByRole("alert")).toHaveTextContent("The HomeData service did not answer.");
    expect(screen.queryByText("relays timed out")).not.toBeInTheDocument();
    expect(screen.queryByText("Reading the agent…")).not.toBeInTheDocument();
    expect(screen.queryByRole("blockquote")).not.toBeInTheDocument();
  });
});
