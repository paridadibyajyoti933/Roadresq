export type Priority = "P1" | "P2" | "P3";

export interface User {
  id: number;
  username: string;
  role: "operator" | "responder" | "hospital" | "admin";
  display_name: string;
  resource_id: number | null;
  facility_id: number | null;
}

export type Freshness = "FRESH" | "DELAYED" | "STALE" | "UNAVAILABLE";

export interface Resource {
  id: number;
  code: string;
  name: string;
  type: string;
  agency: string;
  capability_tags: string[];
  availability: "AVAILABLE" | "ASSIGNED" | "RETURNING" | "OFF_DUTY";
  last_lat: number | null;
  last_lon: number | null;
  last_fix_at: string | null;
  freshness: Freshness;
  fix_age_s: number | null;
  freshness_policy: { fresh_max_s: number; delayed_max_s: number; stale_max_s: number };
}

/** Every ETA comes with these; the UI must show them. */
export interface RouteMeta {
  provider: string;
  computed_at: string;
  traffic_note: string;
  origin_snap_m: number;
}

export interface Candidate {
  resource: Resource;
  rank: number;
  eta_s: number;
  distance_m: number;
  score: number;
  score_parts: Record<string, number>;
  why: string;
  quality: { freshness: Freshness; fix_age_s: number | null; snap_m: number | null; eta_source: string };
}

export interface Excluded {
  resource: Resource;
  why_not: string[];
  overridable: boolean;
}

export interface CandidateSet extends RouteMeta {
  candidates: Candidate[];
  excluded: Excluded[];
  close_call: { flag: boolean; gap: number | null; threshold: number };
  gate: { passed: boolean; required: boolean; checks: string[]; skip_reasons: Record<string, string> };
  override_reasons: string[];
}

export interface Route extends RouteMeta {
  eta_s: number;
  distance_m: number;
  geometry: [number, number][];
}

/** Only a suggestion: the crew accepts or declines. */
export interface Reroute extends RouteMeta {
  off_route_m: number;
  later_s: number;
  eta_s: number;
  distance_m: number;
}

/** SIMULATED message to a crew or a hospital. */
export interface Dispatch {
  delivery_status: "QUEUED" | "SENT" | "DELIVERED" | "FAILED" | "ACKED" | "CANCELLED";
  retry_count: number;
}

export interface Task {
  id: number;
  key: string;
  owner_role: User["role"];
  title: string;
  status: string;
  by_action: boolean;
  completion_evidence: string | null;
  escalation_level: number;
  seconds_left: number | null;
}

export interface Escalation {
  id: number;
  incident_id: number;
  level: number;
  target_role: string;
  reason: string;
  created_at: string;
  resolved_at: string | null;
  resolution: string | null;
  task_status: string;
  owner_role: string;
  location_text: string | null;
}

/** Synthetic sample data, never live capacity. */
export interface Facility {
  id: number;
  code: string;
  name: string;
  lat: number;
  lon: number;
  capability_tags: string[];
  scheme_designated: boolean;
  source: string;
  last_verified_at: string | null;
}

export interface FacilityOptions extends RouteMeta {
  origin: string;
  compared_capabilities: string[];
  options: { facility: Facility; eta_s: number | null; distance_m: number | null; rejected: boolean; trade_off: string }[];
}

export interface Referral {
  id: number;
  facility_id: number;
  facility: Facility;
  contacted_at: string;
  response_at: string | null;
  status: "PENDING" | "ACCEPTED" | "REJECTED";
  reason: string | null;
  team_ready_at: string | null;
  eta_s: number | null;
  eta_source: { provider: string; computed_at: string; traffic_note: string } | null;
  handover_at: string | null;
  handover_confirmed_by: string | null;
  mist_mechanism: string | null;
  mist_injuries: string | null;
  mist_signs: string | null;
  mist_treatment: string | null;
  mist_submitted_at: string | null;
  message: Dispatch | null;
}

export interface Incident {
  id: number;
  received_at: string;
  updated_at: string;
  source_type: string;
  lat: number;
  lon: number;
  location_text: string | null;
  highway_ref: string | null;
  location_confidence: string;
  reported_injured_count: number;
  patients_count: number;
  description: string | null;
  verification_status: string;
  priority: Priority | null;
  priority_reason: string | null;
  workflow_state: string;
  dup_of_id: number | null;
  parent_id: number | null;
  dup_status: string;
  disposition: string | null;
  closure_exception: string | null;
  source_payload: Record<string, unknown> | null;
  is_synthetic: boolean;
  suggested_priority: Priority;
  suggested_priority_reason: string;
  allowed_transitions: string[];
  open_escalations: number;
  next_due: { task: string; key: string; owner_role: string; due_at: string; seconds_left: number } | null;
  assignment: { id: number; status: string; assigned_at: string; assigned_by: string; resource: Resource; dispatch: Dispatch | null; reroute: Reroute | null } | null;
  referral: Referral | null;
  referrals?: Referral[];
  closure_missing?: string[];
  same_crash?: { id: number; workflow_state: string; priority: Priority | null; patients_count: number }[];
}

export interface TimelineEvent {
  id: number;
  at: string;
  actor: string;
  role: string;
  event_type: string;
  field: string | null;
  prev_value: string | null;
  new_value: string | null;
  note: string | null;
  source: string;
}
