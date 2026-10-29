export type AttackClass = "Normal" | "DoS" | "Probe" | "R2L" | "U2R";

export interface HealthResponse {
  status: string;
  model_version: string;
}

export interface ModelInfo {
  model_type: string;
  model_version: string;
  artifact_sha256: string;
  sklearn_version: string;
  input_feature_count: number;
  model_feature_count: number;
  expected_features: string[];
  classes: AttackClass[];
}

export interface DemoBatch {
  time_seconds: number;
  record_end: number;
  attack_share: number;
  attack_class: Exclude<AttackClass, "Normal"> | null;
  alarm_count: number;
  dominant_class_count: number;
  confidence: number | null;
}

export interface DemoPrediction {
  record_number: number;
  predicted_class: AttackClass;
  confidence: number | null;
}

export interface IncidentEvidence {
  suspicious_records: number;
  protocol: string;
  service: string;
  flag: string;
  median_duration: string;
  median_source_bytes: string;
  median_destination_bytes: string;
  mean_connection_count: string;
  mean_syn_error_rate: string;
}

export interface DemoIncident {
  id: string;
  attack_class: Exclude<AttackClass, "Normal">;
  priority: string;
  start_record: number;
  end_record: number;
  close_record: number;
  start_seconds: number;
  end_seconds: number;
  event_count: number;
  confidence: string;
  recommendation: string;
  evidence: IncidentEvidence;
}

export interface DemoPayload {
  test: {
    mode: "short_window" | "random_window" | "full_test";
    seed: number | null;
    source_start: number | null;
    source_end: number | null;
  };
  total_records: number;
  batch_size: number;
  interval_ms: number;
  batches: DemoBatch[];
  predictions: DemoPrediction[];
  incidents: DemoIncident[];
  evaluation: {
    processed: number;
    accuracy: number;
    missed_attacks: number;
    false_alarms: number;
    class_counts: Record<string, number>;
    confusion: {
      row_labels: string[];
      column_labels: string[];
      values: number[][];
    };
  };
}

export interface DashboardData {
  health: HealthResponse;
  model: ModelInfo;
  demo: DemoPayload;
}

export type TestMode = "short_window" | "random_window" | "full_test";

export interface TestModeInfo {
  mode: TestMode;
  name: string;
  description: string;
  record_count: number;
  available: boolean;
}

export interface TestModesResponse {
  modes: TestModeInfo[];
}

export interface ApplicationData {
  health: HealthResponse;
  model: ModelInfo;
  testModes: TestModeInfo[];
}

export type TestSessionStatus = "queued" | "running" | "completed" | "failed";

export interface TestSession {
  session_id: string;
  mode: TestMode;
  seed: number | null;
  source_start: number | null;
  source_end: number | null;
  status: TestSessionStatus;
  stage: string;
  progress_percent: number;
  processed_records: number;
  total_records: number;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  error: string | null;
  result_available: boolean;
}

export type IncidentStatus = "Nowy" | "Potwierdzony" | "Zamknięty";
