import type { Setpoint } from "./hooks/useWiserRoom";

const ENDPOINT = import.meta.env.VITE_API_ENDPOINT || "http://localhost:8080";

export interface WiserState {
  hot_water_channels: HotWaterChannel[];
  heating_channels: HeatingChannel[];
  rooms: Room[];
  room_stats: RoomStat[];
  schedules: Schedule[];
}

export interface HotWaterChannel {
  id: number;
  is_firing: boolean;
  control_source: string;
  boost_ends_at_unix: number | null;
  schedule_id: number | null;
}

export interface HeatingChannel {
  id: number;
  is_firing: boolean;
  demand_percent: number;
  room_ids: number[];
}

export interface Room {
  id: number;
  name: string;
  room_stat_id: number;
  current_temperature: number;
  setpoint_temperature: number;
  demand_percent: number;
  is_firing: boolean;
  control_source: string;
  boost_ends_at_unix: number | null;
  schedule_id: number | null;
  next_setpoint_unix: number | null;
}

export interface RoomStat {
  id: number;
  temperature: number;
  humidity: number;
}

export interface Schedule {
  id: number,
  type: "HotWater" | "Heating",
  monday: ScheduleSetpoint[],
  tuesday: ScheduleSetpoint[],
  wednesday: ScheduleSetpoint[],
  thursday: ScheduleSetpoint[],
  friday: ScheduleSetpoint[],
  saturday: ScheduleSetpoint[],
  sunday: ScheduleSetpoint[],
}

export interface ScheduleSetpoint {
  hour: number,
  minutes: number,
  temperature: number
}

export const getState = async (): Promise<WiserState> => {
  const res = await fetch(ENDPOINT, { credentials: "include", headers: apiHeaders() });
  const js = await res.json();
  return js;
};

export const refreshCache = async (): Promise<void> => {
  await fetch(`${ENDPOINT}?ignore_cache=true`, { credentials: "include", headers: apiHeaders() });
};

export const boostHeating = async (
  roomId: number,
  setpoint: Setpoint,
): Promise<WiserState> => {
  const nowInSeconds = Math.floor(Date.now() / 1000);
  const diffInSeconds = setpoint.untilUnix - nowInSeconds;
  const minutesAway = Math.ceil(diffInSeconds / 60);
  const res = await fetch(`${ENDPOINT}/heating/${roomId}/boost`, {
    method: "PATCH",
    body: JSON.stringify({
      temperature: setpoint.temperature,
      duration_minutes: minutesAway,
    }),
    headers: {
      ...apiHeaders(),
      "Content-Type": "application/json",
    },
    credentials: "include",
  });

  const resp = await res.json();
  return resp;
};

export const cancelHeatingBoost = async (
  roomId: number,
): Promise<WiserState> => {
  const res = await fetch(`${ENDPOINT}/heating/${roomId}/boost/cancel`, {
    method: "PATCH",
    credentials: "include",
    headers: apiHeaders()
  });

  const resp = await res.json();
  return resp;
};

export const boostHotWater = async (chId: number, durationMinutes: number) => {
  const res = await fetch(`${ENDPOINT}/hot_water/${chId}/boost`, {
    method: "PATCH",
    body: JSON.stringify({
      duration_minutes: durationMinutes,
    }),
    headers: {
      ...apiHeaders(),
      "Content-Type": "application/json",
    },
    credentials: "include",
  });

  const resp = await res.json();
  return resp;
};

export const cancelHotWaterBoost = async (chId: number) => {
  const res = await fetch(`${ENDPOINT}/hot_water/${chId}/boost/cancel`, {
    method: "PATCH",
    credentials: "include",
    headers: apiHeaders()
  });

  const resp = await res.json();
  return resp;
};


export const updateSchedule = async (schedule: Schedule): Promise<WiserState> => {
  const res = await fetch(`${ENDPOINT}/schedule`, {
    method: "PATCH",
    body: JSON.stringify(schedule),
    headers: {
      ...apiHeaders(),
      "Content-Type": "application/json",
    },
    credentials: "include",
  });

  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(typeof body?.detail === "string" ? body.detail : `Request failed (${res.status})`);
  }
  return res.json();
};

function apiHeaders(): Record<string, string> {
  if (import.meta.env.VITE_API_KEY === undefined) {
    return {}
  }
  return  { "X-Api-Key": import.meta.env.VITE_API_KEY };
}
