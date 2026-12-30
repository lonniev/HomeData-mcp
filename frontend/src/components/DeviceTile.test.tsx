import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import DeviceTile from "./DeviceTile.tsx";
import type { Device } from "../lib/mcp.ts";

const { registerHomeData } = await import("../i18n/index.ts");
await registerHomeData();

/** As the HomeData app sent it on 2026-12-29: reachable, battery service present, nothing read. */
const unread: Device = {
  device_id: "651b387e-50b3-58a9-a740-a294057b5296",
  accessory: "Basement Sensor",
  room: "Laundry",
  manufacturer: "Onvis",
  model: "SMS1",
  category: "772AFB8E-8D2F-455E-90E5-9852E6C4DD31",
  reachable: true,
  battery: { level: null, low: false, charging: null },
  readings: [],
};

const read: Device = {
  ...unread,
  battery: { level: 87, low: false, charging: null },
  readings: [
    {
      service: "Basement Sensor",
      service_type: "0000008A-0000-1000-8000-0026BB765291",
      characteristic_type: "00000011-0000-1000-8000-0026BB765291",
      name: "Current Temperature",
      value: 12.5,
      format: "float",
      unit: "°C",
      observed_at: "2026-12-29T23:41:12Z",
    },
    {
      service: "Basement Sensor",
      service_type: "00000082-0000-1000-8000-0026BB765291",
      characteristic_type: "00000010-0000-1000-8000-0026BB765291",
      name: "Current Relative Humidity",
      value: 58,
      format: "float",
      unit: "%",
      observed_at: "2026-12-29T23:41:12Z",
    },
  ],
};

describe("DeviceTile", () => {
  it("shows no battery label when the level did not arrive", () => {
    render(<DeviceTile device={unread} temp="C" />);
    expect(screen.getByText("Basement Sensor")).toBeInTheDocument();
    expect(screen.getByText("—")).toBeInTheDocument();
    expect(screen.queryByText(/Battery/)).not.toBeInTheDocument();
  });

  it("leads with the temperature and lists humidity and the battery level", () => {
    render(<DeviceTile device={read} temp="C" />);
    expect(screen.getByText("12.5°C")).toBeInTheDocument();
    expect(screen.getByText("58 %")).toBeInTheDocument();
    expect(screen.getByText("Battery 87%")).toBeInTheDocument();
    expect(screen.queryByText("—")).not.toBeInTheDocument();
  });

  const firmware = "OPENTHREAD/belkin_wemo_stage_mr3qp1_cert-00016-gcc5734f47-dirty; K32W061; May 12 2023 18:26:26";
  const firmwareReading = {
    ...read.readings[1],
    characteristic_type: "firmware",
    name: "Firmware Revision",
    value: firmware,
    format: "string",
    unit: "",
  };

  it.each([
    ["secondary", [read.readings[0], firmwareReading]],
    ["primary", [firmwareReading]],
  ])("shows a long %s reading in full and wraps it inside the tile", (position, readings) => {
    render(<DeviceTile device={{ ...read, accessory: "TubeLamp", readings }} temp="C" />);
    const value = screen.getByText(firmware);
    expect(value.textContent).toBe(firmware);
    expect(value).toHaveAttribute("title", firmware);
    expect(value).toHaveClass("min-w-0", "max-w-full", "[overflow-wrap:anywhere]");
    if (position === "secondary") {
      expect(value.parentElement).toHaveClass("min-w-0", "max-w-full", "flex-wrap", "[overflow-wrap:anywhere]");
    }
    const tile = value.closest("article");
    expect(tile).toHaveClass("tile", "min-w-0", "overflow-hidden");
  });
});
