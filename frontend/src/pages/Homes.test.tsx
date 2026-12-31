import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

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
  // Profile lookups for a chosen agent stay offline in these tests.
  vi.stubGlobal("fetch", vi.fn(async () => new Response("{}", { status: 503 })));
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

afterEach(() => {
  vi.unstubAllGlobals();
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

  describe("Add home form", () => {
    const toggle = () => screen.getByRole("button", { name: "Add home" });
    const agentInput = () => screen.getByRole("textbox", { name: "Agent npub or NIP-05" });
    const shortName = () => screen.getByRole("textbox", { name: "Label" });
    const show = () => render(<MemoryRouter><Homes /></MemoryRouter>);

    const expectCollapsed = () => {
      expect(toggle()).toHaveAttribute("aria-expanded", "false");
      expect(screen.queryByPlaceholderText("name@domain")).not.toBeInTheDocument();
      expect(screen.queryByPlaceholderText("Short name")).not.toBeInTheDocument();
      expect(screen.queryByRole("button", { name: "Add" })).not.toBeInTheDocument();
    };

    const open = () => {
      fireEvent.click(toggle());
      expect(toggle()).toHaveAttribute("aria-expanded", "true");
      const panel = document.getElementById(toggle().getAttribute("aria-controls") ?? "");
      expect(panel).not.toBeNull();
      expect(panel).toContainElement(agentInput());
      expect(agentInput()).toHaveFocus();
      return panel!;
    };

    const fill = async () => {
      fireEvent.paste(agentInput(), { clipboardData: { getData: () => TEST_AGENT } });
      fireEvent.change(shortName(), { target: { value: "Farm" } });
      await waitFor(() => expect(screen.getByRole("button", { name: "Add" })).toBeEnabled());
    };

    it.each([false, true])("starts collapsed, focuses the first input when opened, and discards a cancelled draft (has homes: %s)", async (hasHomes) => {
      if (hasHomes) homesState.homes = [card({})];
      show();
      expectCollapsed();
      const panel = open();
      await fill();
      fireEvent.click(within(panel).getByRole("button", { name: "Cancel" }));
      expectCollapsed();
      expect(toggle()).toHaveFocus();
      expect(addHome).not.toHaveBeenCalled();

      open();
      expect(agentInput()).toHaveValue("");
      expect(shortName()).toHaveValue("");
      fireEvent.keyDown(agentInput(), { key: "Escape" });
      expectCollapsed();
      expect(toggle()).toHaveFocus();

      open();
      fireEvent.click(toggle());
      expectCollapsed();
      expect(toggle()).toHaveFocus();
    });

    it("puts Add and Cancel in the header row beside the Add home title, above the inputs", () => {
      homesState.homes = [card({})];
      show();
      const panel = open();
      const title = within(panel).getByRole("heading", { name: "Add home" });
      const header = title.parentElement!;
      expect(within(header).getAllByRole("button").map((button) => button.textContent)).toEqual(["Add", "Cancel"]);
      expect(panel.firstElementChild).toBe(header);
      expect(header.contains(agentInput())).toBe(false);
      expect(within(panel).getAllByRole("button", { name: /^(Add|Cancel)$/ })).toHaveLength(2);
      expect(panel.lastElementChild).toBe(shortName());
      expect(within(header).getByRole("button", { name: "Add" })).toBeDisabled();
    });

    it("adds the first home, then collapses and restores focus after the list reloads", async () => {
      const view = show();
      open();
      await fill();
      let finish!: () => void;
      reload.mockImplementation(() => new Promise<void>((resolve) => {
        homesState.loading = true;
        view.rerender(<MemoryRouter><Homes /></MemoryRouter>);
        finish = () => {
          homesState.loading = false;
          homesState.homes = [card({ label: "Farm" })];
          view.rerender(<MemoryRouter><Homes /></MemoryRouter>);
          resolve();
        };
      }));

      fireEvent.click(screen.getByRole("button", { name: "Add" }));
      await waitFor(() => expect(reload).toHaveBeenCalled());
      expect(addHome).toHaveBeenCalledWith(TEST_AGENT, "Farm");
      await act(async () => finish());
      expect(await screen.findByText("Farm")).toBeInTheDocument();
      expectCollapsed();
      expect(toggle()).toHaveFocus();
    });

    it("keeps the draft open after a failed add and collapses after a successful retry", async () => {
      homesState.homes = [card({})];
      addHome.mockRejectedValueOnce(new Error("unavailable"));
      show();
      open();
      await fill();
      fireEvent.click(screen.getByRole("button", { name: "Add" }));
      expect(await screen.findByRole("alert")).toBeInTheDocument();
      expect(toggle()).toHaveAttribute("aria-expanded", "true");
      expect(shortName()).toHaveValue("Farm");

      fireEvent.click(screen.getByRole("button", { name: "Add" }));
      await waitFor(() => expectCollapsed());
      expect(addHome).toHaveBeenCalledTimes(2);
      expect(screen.queryByRole("alert")).not.toBeInTheDocument();
      await waitFor(() => expect(toggle()).toHaveFocus());
    });
  });
});
