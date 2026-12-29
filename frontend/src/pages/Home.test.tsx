import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

const latestSnapshot = vi.fn();
const liveSnapshot = vi.fn();
const priceOf = vi.fn();

vi.mock("../lib/mcp.ts", () => ({
  latestSnapshot: (a: string) => latestSnapshot(a),
  liveSnapshot: (a: string) => liveSnapshot(a),
  priceOf: (t: string) => priceOf(t),
}));

const { default: Home } = await import("./Home.tsx");
const { registerHomeData } = await import("../i18n/index.ts");
await registerHomeData();

beforeEach(() => {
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

    release({
      snapshot_id: "s1",
      taken_at: new Date().toISOString(),
      home: "Night house",
      complete: true,
      parts_missing: [],
      devices: [],
    });
    expect(await screen.findByText("Night house")).toBeInTheDocument();
    expect(screen.queryByText("Reading the house…")).not.toBeInTheDocument();
    expect(screen.queryByRole("blockquote")).not.toBeInTheDocument();
  });

  it("hands off to the error, not the scroller, when the read fails", async () => {
    latestSnapshot.mockRejectedValue(new Error("not an owner"));
    render(<MemoryRouter><Home /></MemoryRouter>);
    fireEvent.click(screen.getByRole("button", { name: /Latest/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("not an owner");
    expect(screen.queryByRole("blockquote")).not.toBeInTheDocument();
  });
});
