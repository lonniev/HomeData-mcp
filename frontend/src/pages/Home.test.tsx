import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

const latestSnapshot = vi.fn();
const liveSnapshot = vi.fn();
const priceOf = vi.fn();

const TEST_AGENT = "npub1xunf43pukyqhp2lee67y9d77zgdxdccc85g42y659y27k6e9tkjs8q54v0";

vi.mock("../lib/mcp.ts", async (real) => ({
  ...(await real<object>()),
  latestSnapshot: (a: unknown) => latestSnapshot(a),
  liveSnapshot: (a: unknown) => liveSnapshot(a),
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

const { default: Home, forgetHomeSnapshot } = await import("./Home.tsx");
const { registerHomeData } = await import("../i18n/index.ts");
await registerHomeData();

const nightHouse = {
  snapshot_id: "s1",
  taken_at: new Date().toISOString(),
  home: "Night house",
  complete: true,
  parts_missing: [],
  devices: [
    {
      device_id: "d1",
      accessory: "Porch",
      room: "Outside",
      reachable: true,
      battery: null,
      readings: [],
    },
  ],
};

beforeEach(() => {
  forgetHomeSnapshot();
  latestSnapshot.mockReset();
  liveSnapshot.mockReset();
  priceOf.mockReset().mockResolvedValue(2);
});

describe("Home", () => {
  it("keeps the empty state until a read starts, then the scroller, then the rooms", async () => {
    let release!: (value: unknown) => void;
    latestSnapshot.mockReturnValue(new Promise((resolve) => { release = resolve; }));
    render(<MemoryRouter><Home /></MemoryRouter>);
    expect(screen.getByText("Choose Latest or Read now to see the rooms.")).toBeInTheDocument();
    expect(screen.queryByRole("blockquote")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Latest/ }));
    expect(await screen.findByText("Reading the house…")).toBeInTheDocument();
    expect(screen.getByRole("blockquote")).toBeInTheDocument();
    expect(screen.queryByText("Choose Latest or Read now to see the rooms.")).not.toBeInTheDocument();

    release(nightHouse);
    expect(await screen.findByText("Night house")).toBeInTheDocument();
    expect(screen.queryByText("Reading the house…")).not.toBeInTheDocument();
    expect(screen.queryByRole("blockquote")).not.toBeInTheDocument();
  });

  it("hands off to a friendly error, not the scroller or the raw refusal, when the read fails", async () => {
    latestSnapshot.mockRejectedValue(new Error("not an owner"));
    render(<MemoryRouter><Home /></MemoryRouter>);
    fireEvent.click(screen.getByRole("button", { name: /Latest/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("The house could not be read just now.");
    expect(screen.queryByText("not an owner")).not.toBeInTheDocument();
    expect(screen.queryByRole("blockquote")).not.toBeInTheDocument();
  });

  it("shows the quote scroller for the whole Latest or Read now call, even after a snapshot is already on screen", async () => {
    latestSnapshot.mockResolvedValue(nightHouse);
    let release!: (value: unknown) => void;
    liveSnapshot.mockReturnValue(new Promise((resolve) => { release = resolve; }));
    render(<MemoryRouter><Home /></MemoryRouter>);
    fireEvent.click(screen.getByRole("button", { name: /Latest/ }));
    expect(await screen.findByText("Night house")).toBeInTheDocument();
    expect(screen.getByText("Porch")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Read now/ }));
    expect(await screen.findByText("Reading the house…")).toBeInTheDocument();
    expect(screen.getByRole("blockquote")).toBeInTheDocument();
    expect(screen.queryByText("Porch")).not.toBeInTheDocument();

    release({ ...nightHouse, snapshot_id: "s2" });
    expect(await screen.findByText("Porch")).toBeInTheDocument();
    expect(screen.queryByText("Reading the house…")).not.toBeInTheDocument();
    expect(screen.queryByRole("blockquote")).not.toBeInTheDocument();
  });

  it("maps app_timeout to a short banner and keeps the last snapshot", async () => {
    latestSnapshot.mockResolvedValue(nightHouse);
    liveSnapshot.mockRejectedValue(
      Object.assign(new Error("the HomeData app did not answer; is the HomeData app running and is this reader on its allowlist?"), {
        error_code: "app_timeout",
      }),
    );
    render(<MemoryRouter><Home /></MemoryRouter>);
    fireEvent.click(screen.getByRole("button", { name: /Latest/ }));
    expect(await screen.findByText("Night house")).toBeInTheDocument();
    expect(screen.getByText("Porch")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Read now/ }));
    const banner = await screen.findByRole("alert");
    expect(banner).toHaveTextContent("Your HomeData app didn't respond");
    expect(banner).toHaveTextContent("Make sure the HomeData app is open on your Mac or iPad and this reader is on its allowlist.");
    expect(screen.getByText("Night house")).toBeInTheDocument();
    expect(screen.getByText("Porch")).toBeInTheDocument();
    expect(screen.queryByText(/did not answer/)).not.toBeInTheDocument();
    expect(screen.queryByText(/tool_input_invalid/)).not.toBeInTheDocument();
    expect(screen.queryByText(/"success"/)).not.toBeInTheDocument();
  });
});
