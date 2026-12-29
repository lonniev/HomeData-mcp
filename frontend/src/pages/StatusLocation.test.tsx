import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

const now = Math.floor(Date.now() / 1000);
const AGENT = "npub1eqnt262rnj53cpvp0cyfarh5yw8paltenzu2w4u9z767mhdxfy2qc7jpnl";
const selected = vi.fn();

vi.mock("../lib/mcp.ts", () => ({
  agentStatus: async () => ({ relays: ["wss://relay.tollbooth-dpyc.org"], snapshots: 1, times: [now - 60], typical_gap_seconds: 300 }),
}));
vi.mock("../lib/nostr.ts", () => ({ readAgentPublic: async () => ({ profile: { name: "HomeData agent" }, relays: [] }) }));
vi.mock("../lib/homes.ts", () => ({ useHomes: () => ({ selected: selected(), loading: false }) }));
vi.mock("../components/AgentMap.tsx", () => ({
  default: ({ location, label }: { location: { lat: number; lon: number }; label: string }) => (
    <div role="img" aria-label={label} data-at={`${location.lat},${location.lon}`} />
  ),
}));
vi.mock("@tollbooth-dpyc/web/react", async (real) => ({
  ...(await real<object>()),
  useAppShell: () => ({ session: { signedIn: true } }),
  useTimezone: () => ["America/New_York", "America/New_York"],
}));

const { default: Status } = await import("./Status.tsx");
const { registerHomeData } = await import("../i18n/index.ts");
await registerHomeData();

const home = { key: "h", home_id: "h", agent_npub: AGENT, label: "Farmhouse", home: "Farmhouse", nip05: "",
  last_snapshot_at: null, device_count: 2, publishing: "live", owned: true, registered: false };

beforeEach(() => selected.mockReset());

describe("Status: where the agent runs", () => {
  it("shows a signed-in owner the town, an approximate map and an as-of time with the year", async () => {
    selected.mockReturnValue({ ...home, agent_location: { lat: 44.3, lon: -72.6, precision: "city", place: "Montpelier, VT", at: "2026-12-29T21:39:58Z" } });
    render(<MemoryRouter><Status /></MemoryRouter>);
    expect(await screen.findByText("Montpelier, VT")).toBeInTheDocument();
    expect(screen.getByText(/Approximate, within about 10 km/)).toHaveTextContent("as of Dec 29, 2026, 4:39 PM EST");
    expect(screen.getByRole("img", { name: "Map of where this agent runs" })).toHaveAttribute("data-at", "44.3,-72.6");
  });

  it("shows an exact fix without the approximate note, and coordinates when there is no place", async () => {
    selected.mockReturnValue({ ...home, agent_location: { lat: 44.26012, lon: -72.57539, precision: "exact", place: null, at: "2026-12-29T21:39:58Z" } });
    render(<MemoryRouter><Status /></MemoryRouter>);
    expect(await screen.findByText("44.26012, -72.57539")).toBeInTheDocument();
    expect(screen.queryByText(/Approximate/)).not.toBeInTheDocument();
  });

  it("shows nothing when the owner shares no location", async () => {
    selected.mockReturnValue({ ...home, agent_location: null });
    render(<MemoryRouter><Status /></MemoryRouter>);
    expect(await screen.findByText("Publishing")).toBeInTheDocument();
    expect(screen.queryByRole("img", { name: "Map of where this agent runs" })).not.toBeInTheDocument();
  });
});
