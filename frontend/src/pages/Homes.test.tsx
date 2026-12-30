import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

const TEST_AGENT = "npub1xunf43pukyqhp2lee67y9d77zgdxdccc85g42y659y27k6e9tkjs8q54v0";
const addHome = vi.fn();
const renameHome = vi.fn();
const removeHome = vi.fn();
const readerIdentity = vi.fn();
const reload = vi.fn();
const select = vi.fn();
const homesState = {
  homes: [] as unknown[],
  selected: null as unknown,
  loading: false,
  error: false,
  select,
  reload,
};

vi.mock("../lib/mcp.ts", () => ({
  addHome: (...a: unknown[]) => addHome(...a),
  renameHome: (...a: unknown[]) => renameHome(...a),
  removeHome: (...a: unknown[]) => removeHome(...a),
  readerIdentity: () => readerIdentity(),
}));
vi.mock("../lib/homes.ts", () => ({
  useHomes: () => homesState,
  homeKey: (home: { key?: string; home_id?: string; agent_npub: string }) => home.key || home.home_id || home.agent_npub,
}));

const { default: Homes } = await import("./Homes.tsx");
const { registerHomeData } = await import("../i18n/index.ts");
await registerHomeData();

beforeEach(() => {
  addHome.mockReset().mockResolvedValue({ agent_npub: TEST_AGENT, label: "Farm" });
  renameHome.mockReset().mockResolvedValue({});
  removeHome.mockReset().mockResolvedValue({});
  readerIdentity.mockReset().mockResolvedValue({ reader_npub: "npub1reader" });
  reload.mockReset().mockResolvedValue(undefined);
  homesState.homes = [];
  homesState.selected = null;
  homesState.loading = false;
  homesState.error = false;
});

describe("Homes", () => {
  it("shows the empty state with the reader npub to allowlist, not an agent npub", async () => {
    render(<MemoryRouter><Homes /></MemoryRouter>);
    expect(await screen.findByText("No homes yet")).toBeInTheDocument();
    expect(await screen.findByText("npub1reader")).toBeInTheDocument();
    expect(screen.getByText(/this service's key, not the agent's/)).toBeInTheDocument();
    expect(screen.queryByText(/npub144pd4/)).not.toBeInTheDocument();
  });

  it("lists a home with its status, last seen and device count", async () => {
    homesState.homes = [{
      key: TEST_AGENT,
      home_id: "",
      agent_npub: TEST_AGENT,
      label: "Farmhouse",
      home: "Farmhouse",
      nip05: "farm@example.com",
      last_snapshot_at: new Date().toISOString(),
      device_count: 2,
      publishing: "live",
      owned: true,
      registered: true,
    }];
    homesState.selected = homesState.homes[0];
    render(<MemoryRouter><Homes /></MemoryRouter>);
    expect(await screen.findByText("Farmhouse")).toBeInTheDocument();
    expect(screen.getByText("Publishing")).toBeInTheDocument();
    expect(screen.getByText("2")).toBeInTheDocument();
    expect(screen.getByText("farm@example.com")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Rename" }));
    fireEvent.change(screen.getByDisplayValue("Farmhouse"), { target: { value: "Farm" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(renameHome).toHaveBeenCalledWith(TEST_AGENT, "Farm");
  });

  const card = (over: Record<string, unknown>) => ({
    key: TEST_AGENT,
    home_id: "",
    agent_npub: TEST_AGENT,
    label: "Farmhouse",
    home: "Farmhouse",
    nip05: "",
    last_snapshot_at: new Date().toISOString(),
    device_count: 2,
    publishing: "silent",
    owned: true,
    registered: false,
    ...over,
  });

  it("offers Remove on a discovered home, and removes it only after the confirm", async () => {
    homesState.homes = [card({ key: "home-farm", home_id: "home-farm" })];
    render(<MemoryRouter><Homes /></MemoryRouter>);
    fireEvent.click(await screen.findByRole("button", { name: "Remove" }));
    expect(removeHome).not.toHaveBeenCalled();
    expect(screen.getByText(/snapshots are not deleted/)).toBeInTheDocument();
    const buttons = screen.getAllByRole("button", { name: "Remove" });
    fireEvent.click(buttons[buttons.length - 1]);
    expect(removeHome).toHaveBeenCalledWith(expect.objectContaining({ home_id: "home-farm" }));
  });

  it("cancels a removal without calling the server", async () => {
    homesState.homes = [card({})];
    render(<MemoryRouter><Homes /></MemoryRouter>);
    fireEvent.click(await screen.findByRole("button", { name: "Remove" }));
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(removeHome).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "Cancel" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Remove" })).toBeInTheDocument();
  });
});
