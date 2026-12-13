export type Priority = "P1" | "P2" | "P3";

export interface User {
  id: number;
  username: string;
  role: "operator" | "responder" | "hospital" | "admin";
  display_name: string;
  resource_id: number | null;
  facility_id: number | null;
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
  dup_status: string;
  disposition: string | null;
  is_synthetic: boolean;
  suggested_priority: Priority;
  suggested_priority_reason: string;
  allowed_transitions: string[];
  open_escalations: number;
  next_due: { task: string; key: string; owner_role: string; due_at: string; seconds_left: number } | null;
  closure_missing?: string[];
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
