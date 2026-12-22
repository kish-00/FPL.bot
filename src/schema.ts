/**
 * TypeScript schemas for FPL API responses.
 * These match the Fantasy Premier League bootstrap-static endpoint.
 */

export interface FPLPlayer {
  id: number;
  code: number;
  first_name: string;
  second_name: string;
  web_name: string;
  team: number;
  team_code: number;
  element_type: number; // 1=GK, 2=DEF, 3=MID, 4=FWD
  now_cost: number; // in tenths of £m (e.g. 80 = £8.0m)
  status: "a" | "d" | "n" | "u";
  chance_of_playing_next_round: number | null;
  chance_of_playing_this_round: number | null;
  selected_by_percent: string;
  form: string;
  points_per_game: string;
  ict_index: string;
  ep_this: string;
  ep_next: string;
  minutes: number;
  goals_scored: number;
  assists: number;
  clean_sheets: number;
  goals_conceded: number;
  bonus: number;
  bps: number;
  influence: string;
  creativity: string;
  threat: string;
  transfers_in: number;
  transfers_out: number;
  transfers_in_event: number;
  transfers_out_event: number;
  news: string;
  news_dt: string | null;
  cost_change_start: number;
  cost_change_event: number;
}

export type Position = "GK" | "DEF" | "MID" | "FWD";

export const ELEMENT_TYPE_TO_POSITION: Record<number, Position> = {
  1: "GK",
  2: "DEF",
  3: "MID",
  4: "FWD",
};

export interface FPLTeam {
  id: number;
  name: string;
  short_name: string;
  strength: number;
  strength_attack_home: number;
  strength_attack_away: number;
  strength_defence_home: number;
  strength_defence_away: number;
}

export interface FPLFixture {
  id: number;
  event: number | null;
  team_h: number;
  team_a: number;
  team_h_score: number | null;
  team_a_score: number | null;
  finished: boolean;
  kickoff_time: string | null;
  difficulty_h: number | null;
  difficulty_a: number | null;
}

export interface FPLGameweek {
  id: number;
  name: string;
  deadline_time: string;
  is_current: boolean;
  is_next: boolean;
  is_previous: boolean;
  average_entry_score: number;
}

export interface FBootstrapStatic {
  elements: FPLPlayer[];
  teams: FPLTeam[];
  element_types: Array<{ id: number; singular_name: string; singular_name_short: Position; squad_min_play: number; squad_max_play: number; squad_select: number }>;
  events: FPLGameweek[];
  fixtures: FPLFixture[];
}

// ── Schema validation (runtime, lightweight) ──────────────────────────────

export const bootstrapStaticSchema = {
  elements: "array",
  teams: "array",
  element_types: "array",
  events: "array",
} as const;
