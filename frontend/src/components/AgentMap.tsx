/** A small still street map of where the agent runs: a pin, or a ring for a town-level fix. */

import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import type { AgentLocation } from "../lib/mcp.ts";

const TILES = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const ATTRIBUTION = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>';
/** A 0.1° rounding is within about 8 km of the fix; the ring shows that much. */
const CITY_RADIUS_M = 8000;

export default function AgentMap({ location, label }: { location: AgentLocation; label: string }) {
  const host = useRef<HTMLDivElement | null>(null);
  const { lat, lon, precision } = location;

  useEffect(() => {
    if (!host.current) return undefined;
    const city = precision === "city";
    const map = L.map(host.current, {
      zoomControl: false,
      dragging: false,
      scrollWheelZoom: false,
      doubleClickZoom: false,
      boxZoom: false,
      keyboard: false,
      touchZoom: false,
    }).setView([lat, lon], city ? 9 : 14);
    L.tileLayer(TILES, { attribution: ATTRIBUTION, maxZoom: 19 }).addTo(map);
    if (city) {
      L.circle([lat, lon], { radius: CITY_RADIUS_M, color: "#f2b33d", weight: 2, fillOpacity: 0.12 }).addTo(map);
    } else {
      L.circleMarker([lat, lon], { radius: 7, color: "#fff", weight: 2, fillColor: "#e0453a", fillOpacity: 1 }).addTo(map);
    }
    return () => {
      map.remove();
    };
  }, [lat, lon, precision]);

  // The size sits on this frame, never on the element Leaflet owns, so a re-render cannot drop its classes.
  return (
    <div className="h-28 w-full max-w-xs overflow-hidden rounded-xl">
      <div ref={host} className="h-full w-full" role="img" aria-label={label} />
    </div>
  );
}
