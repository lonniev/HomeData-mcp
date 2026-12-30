/**
 * HomeData's own tools, called through @tollbooth-dpyc/web. Short names: the
 * package prefixes `homedata_` and, for a signed-in owner, adds the npub.
 */

import { callTool, checkPrice, redact } from "@tollbooth-dpyc/web";

/** The frozen UUIDs this operator prices its metered tools under. */
export const TOOL_ID = {
  latest_snapshot: "9ecefc16-9bb8-419f-8685-b8007128b5e2",
  live_snapshot: "e6742270-5829-4920-be7f-388ff0e7057c",
  snapshot_history: "270333ea-9b4a-450e-b5f2-2bf90c9bb5d0",
} as const;

export type PaidTool = keyof typeof TOOL_ID;

interface Refusal {
  success?: boolean;
  error?: string;
  error_code?: string;
}

/** A tool answered `{success: false}`. `error_code` is what the page branches on. */
export class ToolRefusal extends Error {
  readonly error_code?: string;
  constructor(message: string, error_code?: string) {
    super(message);
    this.name = "ToolRefusal";
    this.error_code = error_code;
  }
}

export function errorCode(reason: unknown): string | undefined {
  if (reason && typeof reason === "object" && "error_code" in reason) {
    const code = (reason as { error_code?: unknown }).error_code;
    return typeof code === "string" ? code : undefined;
  }
  return undefined;
}

function refuse<T extends Refusal>(answer: T, tool: string): T {
  if (answer.success === false) {
    throw new ToolRefusal(redact(answer.error ?? `${tool} refused`), answer.error_code);
  }
  return answer;
}

export interface AgentStatus extends Refusal {
  relays: string[];
  snapshots: number;
  /** Epoch seconds of each snapshot, newest first. */
  times: number[];
  typical_gap_seconds?: number | null;
  newest_at?: string;
  oldest_at?: string;
  /** The agent's relays that returned the newest snapshot. */
  newest_on?: string[];
  note?: string;
}

export interface Reading {
  service: string;
  service_type?: string;
  characteristic_type: string;
  name: string;
  value: unknown;
  format?: string;
  unit: string | null;
  observed_at: string;
}

export interface Device {
  device_id: string;
  accessory: string;
  room: string;
  manufacturer?: string | null;
  model?: string | null;
  category?: string;
  reachable: boolean;
  /** `level` is null when the battery's level did not arrive with this snapshot. */
  battery: { level: number | null; low: boolean; charging: boolean | null } | null;
  readings: Reading[];
}

export interface Snapshot extends Refusal {
  snapshot_id: string;
  taken_at: string;
  home: string;
  complete: boolean;
  parts_missing: number[];
  devices: Device[];
}

export interface Series {
  service: string;
  name: string;
  characteristic_type: string;
  unit: string | null;
  /** `[epoch seconds, value]`, oldest first. */
  points: [number, number][];
}

export interface DeviceHistory {
  device_id: string;
  accessory: string;
  room: string;
  series: Series[];
}

export interface History extends Refusal {
  home: string;
  snapshots: number;
  oldest_at: string;
  newest_at: string;
  devices: DeviceHistory[];
}

export interface HomeSummary {
  /** Grouping key: ``home.id`` when the snapshot has one, else the agent npub. */
  key: string;
  home_id: string;
  agent_npub: string;
  agent_npubs?: string[];
  label: string;
  home: string;
  nip05: string;
  last_snapshot_at: string | null;
  device_count: number | null;
  publishing: "live" | "late" | "silent";
  owned: boolean;
  registered: boolean;
  /** Where the home's newest publisher runs, from its sealed snapshot; only for a caller it names. */
  agent_location?: AgentLocation | null;
}

/** SPEC.md's `agent_location`: coordinates rounded to the owner's chosen precision. */
export interface AgentLocation {
  lat: number;
  lon: number;
  precision: "city" | "exact";
  place: string | null;
  /** ISO-8601: when the device located itself. */
  at: string;
}

export interface HomesPage extends Refusal {
  total: number;
  limit: number;
  offset: number;
  homes: HomeSummary[];
}

export interface ReaderIdentity extends Refusal {
  reader_npub: string;
  spec?: string;
}

/** Free: whether the agent is publishing. One call per page view, or per Refresh. */
export async function agentStatus(agent: string): Promise<AgentStatus> {
  return refuse(await callTool<AgentStatus>("agent_status", { agent_npub: agent }), "agent_status");
}

/** Free: this reader's npub, the one the HomeData app must allowlist. */
export async function readerIdentity(): Promise<ReaderIdentity> {
  return refuse(await callTool<ReaderIdentity>("reader_identity", {}), "reader_identity");
}

/** Free: the signed-in patron's homes, every page. */
export async function myHomes(): Promise<HomesPage> {
  const first = refuse(await callTool<HomesPage>("my_homes", { limit: 50, offset: 0 }), "my_homes");
  const homes = [...first.homes];
  while (homes.length < first.total) {
    const next = refuse(await callTool<HomesPage>("my_homes", { limit: 50, offset: homes.length }), "my_homes");
    if (!next.homes.length) break;
    homes.push(...next.homes);
  }
  return { ...first, homes, limit: homes.length, offset: 0 };
}

export async function addHome(agent: string, label = ""): Promise<Refusal & { agent_npub: string; label: string }> {
  return refuse(await callTool("add_home", { agent_npub: agent, label }), "add_home");
}

/** Free: take one entry off this patron's Homes list. No snapshot is deleted. */
export async function removeHome(home: { home_id?: string; agent_npub: string }): Promise<Refusal> {
  const args = home.home_id ? { home_id: home.home_id } : { agent_npub: home.agent_npub };
  return refuse(await callTool("remove_home", args), "remove_home");
}

export async function renameHome(agent: string, label: string): Promise<Refusal> {
  return refuse(await callTool("rename_home", { agent_npub: agent, label }), "rename_home");
}

/** How far back "latest" looks: a day, so a stalled agent still shows its last snapshot. */
const LATEST_WITHIN_HOURS = 24;

function homeArgs(home: { home_id?: string; agent_npub: string }): Record<string, string> {
  return home.home_id ? { home_id: home.home_id, agent_npub: home.agent_npub } : { agent_npub: home.agent_npub };
}

export async function latestSnapshot(home: { home_id?: string; agent_npub: string }): Promise<Snapshot> {
  return refuse(
    await callTool<Snapshot>("latest_snapshot", { ...homeArgs(home), within_hours: LATEST_WITHIN_HOURS }),
    "latest_snapshot",
  );
}

export async function liveSnapshot(home: { home_id?: string; agent_npub: string }): Promise<Snapshot> {
  return refuse(
    await callTool<Snapshot>("live_snapshot", { ...homeArgs(home), wait_seconds: 30 }, { timeoutMs: 60_000 }),
    "live_snapshot",
  );
}

export async function snapshotHistory(home: { home_id?: string; agent_npub: string }): Promise<History> {
  return refuse(await callTool<History>("snapshot_history", homeArgs(home), { timeoutMs: 60_000 }), "snapshot_history");
}

/** The fare for a metered tool in sats; null when unreadable (show no price rather than invent one). */
export function priceOf(tool: PaidTool): Promise<number | null> {
  return checkPrice(TOOL_ID[tool]);
}
