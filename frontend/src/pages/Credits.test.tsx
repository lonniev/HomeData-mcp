import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

const useBalance = vi.fn();

vi.mock("@tollbooth-dpyc/web/react", async (real) => ({
  ...(await real<object>()),
  useBalance: () => useBalance(),
  Wallet: ({ decorateTile }: { decorateTile?: (sats: number) => { name?: string } | undefined }) => (
    <p>Wallet ready {decorateTile?.(100)?.name}</p>
  ),
}));

const { default: Credits } = await import("./Credits.tsx");
const { registerHomeData } = await import("../i18n/index.ts");
await registerHomeData();

beforeEach(() => {
  useBalance.mockReset();
});

describe("Credits", () => {
  it("shows the quote scroller while the wallet is unread, then the wallet", async () => {
    useBalance.mockReturnValue({ bal: null, error: null, sats: null, refresh: async () => {} });
    const { rerender } = render(<MemoryRouter><Credits /></MemoryRouter>);
    expect(screen.getByText("Reading the wallet…")).toBeInTheDocument();
    expect(screen.getByRole("blockquote")).toBeInTheDocument();
    expect(screen.queryByText("Wallet ready")).not.toBeInTheDocument();

    useBalance.mockReturnValue({
      bal: { balance_api_sats: 12 },
      error: null,
      sats: 12,
      refresh: async () => {},
    });
    rerender(<MemoryRouter><Credits /></MemoryRouter>);
    expect(await screen.findByText("Wallet ready Porch light")).toBeInTheDocument();
    expect(screen.queryByText("Reading the wallet…")).not.toBeInTheDocument();
    expect(screen.queryByRole("blockquote")).not.toBeInTheDocument();
  });

  it("hands off to the wallet error, not the scroller", async () => {
    useBalance.mockReturnValue({ bal: null, error: "ledger down", sats: null, refresh: async () => {} });
    render(<MemoryRouter><Credits /></MemoryRouter>);
    expect(screen.getByText("Wallet ready Porch light")).toBeInTheDocument();
    expect(screen.queryByRole("blockquote")).not.toBeInTheDocument();
  });
});
