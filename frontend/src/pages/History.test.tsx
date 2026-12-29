import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

const snapshotHistory = vi.fn();
const priceOf = vi.fn();

vi.mock("../lib/mcp.ts", () => ({
  snapshotHistory: (a: string) => snapshotHistory(a),
  priceOf: (t: string) => priceOf(t),
}));

const { default: History } = await import("./History.tsx");
const { registerHomeData } = await import("../i18n/index.ts");
await registerHomeData();

beforeEach(() => {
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

  it("hands off to the error, not the scroller, when the read fails", async () => {
    snapshotHistory.mockRejectedValue(new Error("history refused"));
    render(<MemoryRouter><History /></MemoryRouter>);
    fireEvent.click(screen.getByRole("button", { name: /Load 5 days/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("history refused");
    expect(screen.queryByRole("blockquote")).not.toBeInTheDocument();
  });
});
