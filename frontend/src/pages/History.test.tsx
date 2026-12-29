import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

const snapshotHistory = vi.fn();
const priceOf = vi.fn();

const TEST_AGENT = "npub1xunf43pukyqhp2lee67y9d77zgdxdccc85g42y659y27k6e9tkjs8q54v0";

vi.mock("../lib/mcp.ts", () => ({
  snapshotHistory: (a: unknown) => snapshotHistory(a),
  priceOf: (t: string) => priceOf(t),
}));
vi.mock("../lib/homes.ts", () => ({
  useHomes: () => ({
    homes: [{ key: TEST_AGENT, home_id: "", agent_npub: TEST_AGENT, label: "Night house", home: "Night house", nip05: "", last_snapshot_at: null, device_count: 1, publishing: "live", owned: true, registered: false }],
    selected: { key: TEST_AGENT, home_id: "", agent_npub: TEST_AGENT, label: "Night house", home: "Night house", nip05: "", last_snapshot_at: null, device_count: 1, publishing: "live", owned: true, registered: false },
    loading: false,
    error: false,
    select: () => {},
    reload: async () => {},
  }),
}));

const { default: History, forgetHistory } = await import("./History.tsx");
const { registerHomeData } = await import("../i18n/index.ts");
await registerHomeData();

beforeEach(() => {
  forgetHistory();
  snapshotHistory.mockReset();
  priceOf.mockReset().mockResolvedValue(3);
});

describe("History", () => {
  it("keeps the empty state until a read starts, then the scroller, then the charts", async () => {
    let release!: (value: unknown) => void;
    snapshotHistory.mockReturnValue(new Promise((resolve) => { release = resolve; }));
    render(<MemoryRouter><History /></MemoryRouter>);
    expect(screen.getByText("Load the history to see a small chart for each reading.")).toBeInTheDocument();
    expect(screen.queryByRole("blockquote")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Load 5 days/ }));
    expect(await screen.findByText("Reading five days of readings…")).toBeInTheDocument();
    expect(screen.getByRole("blockquote")).toBeInTheDocument();

    release({
      home: "Night house",
      snapshots: 2,
      oldest_at: new Date(Date.now() - 3600_000).toISOString(),
      newest_at: new Date().toISOString(),
      devices: [],
    });
    expect(await screen.findByText(/Night house/)).toBeInTheDocument();
    expect(screen.queryByText("Reading five days of readings…")).not.toBeInTheDocument();
    expect(screen.queryByRole("blockquote")).not.toBeInTheDocument();
  });

  it("shows the quote scroller again when Load 5 days is asked a second time", async () => {
    snapshotHistory.mockResolvedValue({
      home: "Night house",
      snapshots: 2,
      oldest_at: new Date(Date.now() - 3600_000).toISOString(),
      newest_at: new Date().toISOString(),
      devices: [],
    });
    render(<MemoryRouter><History /></MemoryRouter>);
    fireEvent.click(screen.getByRole("button", { name: /Load 5 days/ }));
    expect(await screen.findByText(/Night house/)).toBeInTheDocument();

    let release!: (value: unknown) => void;
    snapshotHistory.mockReturnValue(new Promise((resolve) => { release = resolve; }));
    fireEvent.click(screen.getByRole("button", { name: /Load 5 days/ }));
    expect(await screen.findByText("Reading five days of readings…")).toBeInTheDocument();
    expect(screen.getByRole("blockquote")).toBeInTheDocument();

    release({
      home: "Night house",
      snapshots: 3,
      oldest_at: new Date(Date.now() - 3600_000).toISOString(),
      newest_at: new Date().toISOString(),
      devices: [],
    });
    expect(await screen.findByText(/Night house/)).toBeInTheDocument();
    expect(screen.queryByRole("blockquote")).not.toBeInTheDocument();
  });

  it("hands off to a friendly error, not the scroller or the raw refusal, when the read fails", async () => {
    snapshotHistory.mockRejectedValue(new Error("history refused"));
    render(<MemoryRouter><History /></MemoryRouter>);
    fireEvent.click(screen.getByRole("button", { name: /Load 5 days/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("The history could not be read just now.");
    expect(screen.queryByText("history refused")).not.toBeInTheDocument();
    expect(screen.queryByRole("blockquote")).not.toBeInTheDocument();
  });
});
