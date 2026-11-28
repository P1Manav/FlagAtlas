export interface FlagState {
  enabled: boolean
  value: string | number | boolean | null
}

export interface FlagItem {
  id: number
  feature_id: number
  name: string
  description?: string
  type: string
  tags: string[]
  owners: string[]
  states: Record<string, FlagState>
  created_date?: string
  risk_score?: number
  risk_level?: 'low' | 'medium' | 'high' | 'critical'
  is_ownerless?: boolean
  stale_days?: number
}

export interface CodeReference {
  flag: string
  file: string
  line: number
  code_snippet?: string
  ast_type?: string
}

export interface FlagDossier {
  flag_name: string
  importance: 'critical' | 'high' | 'medium' | 'low'
  what_it_protects: string
  effect_when_off: string
  effect_when_missing_or_deleted: string
  effect_of_absence?: string
  confidence: number
  protections: string[]
  ai_explanation?: string | null
  owners: string[]
  tags: string[]
  states: Record<string, FlagState>
  code_references: CodeReference[]
  dependencies: {
    depends_on: string[]
    depended_on_by: string[]
  }
  vulnerabilities: string[]
  leak_findings: {
    exposed_in_client_key: boolean
    locations: string[]
  }
  policy_violations: {
    rule_id: string
    severity: string
    message: string
  }[]
  history: LedgerEntry[]
}

export interface LedgerEntry {
  seq: number
  prev_hash: string
  entry_hash: string
  timestamp: string
  event_type: string
  actor: string
  flag_name: string
  environment: string
  details: Record<string, any>
}

export interface LedgerVerifyResult {
  valid: boolean
  total_entries: number
  head_hash: string
  genesis_hash: string
  message: string
  verified_at: string
}

export interface LeakFinding {
  flag_name: string
  key_type: 'client' | 'server'
  leak_type: 'api_exposure' | 'client_key_secret' | 'stale_credential'
  severity: 'critical' | 'high' | 'medium' | 'low'
  masked_value: string
  environment: string
  endpoint?: string
  description: string
  remediation: string
}

export interface PolicyViolation {
  id: string
  rule_id: string
  severity: 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW'
  flag_name: string
  environment: string
  message: string
  status: 'ACTIVE' | 'RESOLVED'
  auto_reverted: boolean
  loop_guarded: boolean
  first_seen: string
  last_seen: string
}

export interface ActionPreviewRequest {
  flag_name: string
  environment: string
  target_state: {
    enabled: boolean
    value?: string | number | boolean | null
  }
  reason?: string
}

export interface ActionPreviewResponse {
  token: string
  diff_hash: string
  flag_name: string
  environment: string
  current_state: FlagState
  target_state: FlagState
  diff_summary: string
  expires_in_seconds: number
  migration_check: {
    status: 'pass' | 'block' | 'warn'
    unapplied_migrations: string[]
    message: string
  }
}

export interface FlowNode {
  id: string
  label: string
  type: string
  endpoint?: string
  guard_flag?: string
  status: 'active' | 'blocked' | 'unreachable' | 'vulnerable'
  position: { x: number; y: number }
}

export interface FlowEdge {
  id: string
  source: string
  target: string
  label?: string
  animated?: boolean
}

export interface AttackSurfaceNode {
  id: string
  label: string
  name?: string
  type: 'flag' | 'file' | 'endpoint'
  category?: string
  status?: string
  guards?: string[]
  ui_only_flags?: string[]
  path?: string
  method?: string
  is_critical?: boolean
  function?: string
  server_only?: boolean
  tags?: string[]
}

export interface AttackSurfaceEdge {
  source: string
  target: string
  label?: string
  relation?: string
}

export interface AttackSurfaceFlaw {
  flaw_id: string
  category: string
  endpoint: string
  method: string
  guard_flags: string[]
  off_guards: string[]
  severity: string
  title: string
  description: string
  status: string
  probe_status_code?: number | null
  probe_executed?: boolean
}

export interface AttackSurfaceResponse {
  nodes: AttackSurfaceNode[]
  edges: AttackSurfaceEdge[]
  flaws?: AttackSurfaceFlaw[]
  critical_flaws: {
    id: string
    title: string
    severity: string
    endpoint: string
    flag: string
    description: string
    live_probe_status: string
  }[]
  summary?: {
    total_files: number
    total_endpoints: number
    total_flags: number
    vulnerable_flaws: number
  }
}

export interface AIChatCitation {
  flag: string
  file: string
  line: number
}

export interface AIChatResponse {
  answer: string
  citations: AIChatCitation[]
  mode: 'ollama' | 'template_fallback'
  action_note?: string
}

export interface AISuggestion {
  id: string
  type: string
  flag_name: string
  title: string
  description: string
  actionable: boolean
  evidence: string
}

export interface Incident {
  id: string
  title: string
  severity: string
  status: string
  started_at: string
  ended_at?: string
  error_count: number
  affected_endpoint: string
  suspect_flags: {
    flag_name: string
    score: number
    reason: string
    time_delta_seconds: number
    file?: string | null
    line?: number | null
    function?: string | null
    code_ref?: { file: string; line: number; function: string } | null
  }[]
}

export interface ExperimentVariant {
  id?: number | string
  value: string
  percentage: number
  type: string
}

export interface ExperimentFinding {
  rule_id: string
  severity: 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW'
  flag_name: string
  environment: string
  title: string
  evidence: string
  recommendation: string
}

export interface ExperimentItem {
  flag_name: string
  feature_id: number
  environment: string
  is_enabled: boolean
  control_value: string
  control_percentage: number
  variants: ExperimentVariant[]
  total_weight: number
  tags: string[]
  findings: ExperimentFinding[]
  risk_score: number
  status: 'healthy' | 'at_risk' | 'misconfigured'
}

export interface ExperimentGuardResponse {
  experiments: ExperimentItem[]
  findings: ExperimentFinding[]
  summary: {
    total_experiments: number
    at_risk_count: number
    misconfigured_weights_count: number
    total_findings: number
  }
}

export interface IncidentTimelineBucket {
  bucket_index: number
  timestamp: string
  time_label: string
  error_count: number
  flag_change_count: number
  policy_violation_count: number
  has_flag_change: boolean
  has_violation: boolean
  has_error: boolean
  marker_label: string
  incident_ids: number[]
  incidents: Incident[]
  flag_changes: Array<{
    seq: number
    flag_name: string
    event_type: string
    timestamp: string
    actor: string
    environment: string
    details: any
  }>
  policy_violations: Array<{
    id: string
    rule_id: string
    rule_name: string
    flag_name: string
    severity: string
    message: string
    auto_reverted: boolean
  }>
}

export interface IncidentTimelineEvent {
  id: string
  type: 'flag_change' | 'incident' | 'policy_violation'
  timestamp: string
  summary: string
  flag_name?: string
  event_type?: string
  actor?: string
  environment?: string
  endpoint?: string
  service?: string
  status_code?: number
  message?: string
  suspect_flags?: any[]
  rollback_proposal?: any
  rule_id?: string
  rule_name?: string
  severity?: string
  auto_reverted?: boolean
  details?: any
}

export interface IncidentTimelineResponse {
  buckets: IncidentTimelineBucket[]
  events: IncidentTimelineEvent[]
  total_errors: number
  total_flag_changes: number
  total_violations: number
  time_range: {
    start: string
    end: string
    bucket_seconds: number
  }
  suspect_summary?: {
    flag_name: string
    confidence: number
    reason: string
    file?: string | null
    line?: number | null
  } | null
  correlation_disclaimer: string
}

