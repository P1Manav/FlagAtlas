import type {
  ActionPreviewRequest,
  ActionPreviewResponse,
  AIChatResponse,
  AISuggestion,
  AttackSurfaceResponse,
  ExperimentGuardResponse,
  FlagDossier,
  FlagItem,
  FlowEdge,
  FlowNode,
  Incident,
  IncidentTimelineResponse,
  LedgerEntry,
  LedgerVerifyResult,
  LeakFinding,
  PolicyViolation,
} from '../types'

const BASE_URL = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '')

async function apiFetch<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
  const token = localStorage.getItem('flagatlas_token')
  const headers = new Headers(options.headers || {})
  headers.set('Content-Type', 'application/json')
  headers.set('X-FlagAtlas-CSRF', '1')
  headers.set('X-Requested-With', 'XMLHttpRequest')
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`)
  }

  const response = await fetch(`${BASE_URL}${endpoint}`, {
    ...options,
    headers,
    credentials: 'include',
  })

  if (response.status === 401) {
    if (endpoint !== '/api/auth/me' && endpoint !== '/api/auth/login') {
      window.dispatchEvent(new CustomEvent('flagatlas-unauthorized'))
    }
    throw new Error('Unauthorized')
  }

  if (!response.ok) {
    let errorDetail = response.statusText
    try {
      const errJson = await response.json()
      errorDetail = errJson.detail || errJson.message || errorDetail
    } catch {
      // ignore
    }
    throw new Error(errorDetail)
  }

  return response.json()
}

export interface SetupCheckItem {
  id: string
  label: string
  ok: boolean
  status_text: string
  detail: string
  fix_hint: string
  url?: string | null
}

export interface SetupHealthResponse {
  checks: SetupCheckItem[]
  all_core_ok: boolean
  self_flags_status: {
    last_sync_at: string | null
    age_seconds: number | null
    stale: boolean
    last_error: string | null
  }
  urls: {
    flagsmith_ui: string
    flagsmith_api: string
    demo_shop: string
    scenario_lab: string
    api_docs: string
  }
}

export const api = {
  // Auth
  async login(payload: { username?: string; password?: string }): Promise<{ access_token: string; token_type: string }> {
    const res = await fetch(`${BASE_URL}/api/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      credentials: 'include',
    })
    if (!res.ok) {
      let msg = 'Login failed'
      try {
        const j = await res.json()
        if (typeof j.detail === 'string') {
          msg = j.detail
        } else if (Array.isArray(j.detail)) {
          msg = j.detail.map((d: any) => d.msg || JSON.stringify(d)).join(', ')
        } else if (j.message) {
          msg = j.message
        }
      } catch {
        // ignore
      }
      throw new Error(msg)
    }
    const data = await res.json()
    if (data.access_token) {
      localStorage.setItem('flagatlas_token', data.access_token)
    }
    return data
  },

  async logout(): Promise<void> {
    localStorage.removeItem('flagatlas_token')
    await fetch(`${BASE_URL}/api/auth/logout`, { method: 'POST', credentials: 'include' })
  },

  async getMe(): Promise<{ username: string; role: string }> {
    return apiFetch('/api/auth/me')
  },

  // Setup Health & Onboarding
  async getSetupHealth(): Promise<SetupHealthResponse> {
    return apiFetch('/api/setup/health')
  },

  // Flags & Inventory
  async getFlags(): Promise<{ flags: FlagItem[]; count: number }> {
    return apiFetch('/api/flags')
  },

  async getFlagDossier(nameOrId: string): Promise<FlagDossier> {
    return apiFetch(`/api/flags/${encodeURIComponent(nameOrId)}/dossier`)
  },

  // Timeline & Ledger
  async getTimeline(params?: {
    limit?: number
    env?: string
    before_seq?: number
    after_seq?: number
  }): Promise<{ entries: LedgerEntry[]; total: number }> {
    const query = new URLSearchParams()
    if (params?.limit) query.set('limit', String(params.limit))
    if (params?.env) query.set('env', params.env)
    if (params?.before_seq) query.set('before_seq', String(params.before_seq))
    if (params?.after_seq) query.set('after_seq', String(params.after_seq))
    return apiFetch(`/api/timeline?${query.toString()}`)
  },

  async verifyLedger(target: 'live' | 'tamper_copy' = 'live'): Promise<LedgerVerifyResult & { broken_at_seq?: number; target?: string }> {
    const q = target === 'tamper_copy' ? '?target=tamper_copy' : ''
    const res = await apiFetch<any>(`/api/timeline/verify${q}`, { method: 'POST' })
    return {
      valid: Boolean(res.valid),
      total_entries: res.total_entries ?? res.count ?? 0,
      head_hash: res.head_hash ?? res.head ?? '',
      genesis_hash: res.genesis_hash ?? '',
      message: res.message ?? res.error ?? (res.valid ? 'Ledger verified' : 'Ledger invalid'),
      verified_at: res.verified_at ?? new Date().toISOString(),
      broken_at_seq: res.broken_at_seq,
      target: res.target,
    }
  },

  // Leaks
  async getLeaks(): Promise<{ findings: LeakFinding[]; summary: Record<string, number> }> {
    return apiFetch('/api/leaks')
  },

  // Policies
  async getPolicyViolations(): Promise<{ violations: PolicyViolation[]; active_rules: any[]; disclosure?: string }> {
    const res = await apiFetch<any>('/api/policies?history=true')
    return {
      violations: res.violations || [],
      active_rules: res.active_rules || res.rules || [],
      disclosure: res.disclosure,
    }
  },

  async evaluatePolicies(): Promise<{ violations: PolicyViolation[]; active_rules: any[] }> {
    const res = await apiFetch<any>('/api/policies/evaluate', { method: 'POST' })
    return {
      violations: res.violations || [],
      active_rules: res.rules || [],
    }
  },

  // Action Service (Hero Workflow)
  async previewAction(req: ActionPreviewRequest): Promise<ActionPreviewResponse> {
    const res = await apiFetch<any>('/api/actions/preview', {
      method: 'POST',
      body: JSON.stringify(req),
    })
    return {
      ...res,
      token: res.token || res.diff_id,
    }
  },

  async approveAction(token: string, diff_hash: string): Promise<{ approved: boolean; token: string }> {
    return apiFetch('/api/actions/approve', {
      method: 'POST',
      body: JSON.stringify({ diff_id: token, token, diff_hash }),
    })
  },

  async applyAction(
    token: string,
    diff_hash: string
  ): Promise<{
    status: string
    verified: boolean
    ledger_seq: number
    undo_token?: string
    message: string
  }> {
    return apiFetch('/api/actions/apply', {
      method: 'POST',
      body: JSON.stringify({ diff_id: token, token, diff_hash }),
    })
  },

  async undoAction(token: string): Promise<{ status: string; restored_seq: number }> {
    return apiFetch(`/api/actions/undo/${encodeURIComponent(token)}`, {
      method: 'POST',
    })
  },

  // Flow Routes
  async getFlowRoutes(): Promise<{ nodes: FlowNode[]; edges: FlowEdge[] }> {
    return apiFetch('/api/flow')
  },

  async simulateFlow(
    overrides: Record<string, boolean>
  ): Promise<{ nodes: FlowNode[]; edges: FlowEdge[]; simulation: Record<string, any> }> {
    return apiFetch('/api/flow/simulate', {
      method: 'POST',
      body: JSON.stringify({ overrides }),
    })
  },

  // Attack Surface
  async getAttackSurface(): Promise<AttackSurfaceResponse> {
    return apiFetch('/api/attack-surface')
  },

  // AI Copilot
  async getAIHealth(): Promise<{
    status: string
    mode: 'groq' | 'ollama' | 'template_fallback'
    provider?: string
    model?: string
    groq_configured?: boolean
    groq_reachable?: boolean
    ollama_base_url?: string
    ollama_model?: string
    ollama_reachable?: boolean
    read_only: boolean
  }> {
    return apiFetch('/api/ai/health')
  },

  async askAI(question: string): Promise<AIChatResponse> {
    return apiFetch('/api/ai/chat', {
      method: 'POST',
      body: JSON.stringify({ question }),
    })
  },

  async getAISuggestions(flagName?: string): Promise<{ suggestions: AISuggestion[] }> {
    const q = flagName ? `?flag_name=${encodeURIComponent(flagName)}` : ''
    return apiFetch(`/api/ai/suggestions${q}`)
  },

  // Incidents
  async getIncidents(): Promise<{ incidents: Incident[] }> {
    return apiFetch('/api/incidents')
  },

  async getIncidentTimeline(params?: {
    from?: string
    to?: string
    bucket?: string
    env?: string
  }): Promise<IncidentTimelineResponse> {
    const q = new URLSearchParams()
    if (params?.from) q.set('from', params.from)
    if (params?.to) q.set('to', params.to)
    if (params?.bucket) q.set('bucket', params.bucket)
    if (params?.env && params.env !== 'all') q.set('env', params.env)
    const qs = q.toString()
    return apiFetch(`/api/incidents/timeline${qs ? `?${qs}` : ''}`)
  },

  // Constellation Map
  async getConstellation(): Promise<{ nodes: any[]; links: any[] }> {
    return apiFetch('/api/constellation')
  },

  // Access Graph
  async getAccessGraph(): Promise<{
    users: any[]
    groups: any[]
    keys: any[]
    edges: any[]
    oss_limitations: string[]
  }> {
    return apiFetch('/api/access-graph')
  },

  // Targeting & Audience
  async getTargeting(): Promise<{
    segments: any[]
    audience_breakdown: any[]
    sensitive_traits: any[]
  }> {
    return apiFetch('/api/targeting')
  },

  // Self Flags (Module toggles + freshness metadata)
  async getSelfFlagsWithMeta(): Promise<{
    flags: Record<string, boolean>
    last_sync_at: string | null
    stale: boolean
    last_error: string | null
  }> {
    const data = await apiFetch<any>('/api/self-flags')
    const result: Record<string, boolean> = {}
    if (data && typeof data === 'object') {
      if (data.flags && typeof data.flags === 'object') {
        for (const [k, v] of Object.entries(data.flags)) {
          result[k] = typeof v === 'object' && v !== null ? (v as any).enabled !== false : Boolean(v)
        }
      }
      for (const [k, v] of Object.entries(data)) {
        if (k.startsWith('flagatlas_')) {
          result[k] = typeof v === 'object' && v !== null ? (v as any).enabled !== false : Boolean(v)
        }
      }
    }
    return {
      flags: result,
      last_sync_at: data?.last_sync_at ?? null,
      stale: Boolean(data?.stale),
      last_error: data?.last_error ?? null,
    }
  },

  async getSelfFlags(): Promise<Record<string, boolean>> {
    const meta = await this.getSelfFlagsWithMeta()
    return meta.flags
  },

  // Collector Sync
  async syncCollector(): Promise<{ status: string; synced_flags: number; flags_synced?: number; timestamp?: string }> {
    const res = await apiFetch<any>('/api/collector/sync', { method: 'POST' })
    return {
      ...res,
      synced_flags: res.synced_flags ?? res.flags_synced ?? 0,
    }
  },

  // P2: Lab, Gatekeeper, Preview, Postman
  async runSandbox(payload: { scenario?: string; test_type?: string; target_url?: string }): Promise<any> {
    const mapType: Record<string, string> = {
      payment_bypass_probe: 'misuse',
      admin_api_probe: 'tamper',
      debug_leak_probe: 'rate_limit',
    }
    const testType = payload.test_type || mapType[payload.scenario || ''] || 'misuse'
    return apiFetch('/api/sandbox/run', {
      method: 'POST',
      body: JSON.stringify({
        target_url: payload.target_url || 'http://127.0.0.1:8200',
        test_type: testType,
      }),
    })
  },

  async checkMigrationGate(): Promise<{
    status: 'pass' | 'block' | 'warn'
    unapplied_migrations: string[]
    message: string
    migrations?: any[]
  }> {
    const res = await apiFetch<any>('/api/migrations/status')
    const items = res.migrations || res.items || []
    const unapplied = items.filter((m: any) => !m.applied).map((m: any) => `${m.flag_name} -> ${m.migration_id}`)
    return {
      status: unapplied.length > 0 ? 'block' : 'pass',
      unapplied_migrations: unapplied,
      message:
        unapplied.length > 0
          ? `Blocked: ${unapplied.length} flag(s) reference unapplied database migrations.`
          : 'All gated database migrations are applied.',
      migrations: items,
    }
  },

  async toggleStagingPreview(flag_name: string): Promise<any> {
    return apiFetch('/api/preview/toggle', {
      method: 'POST',
      body: JSON.stringify({ flag_name, environment: 'staging' }),
    })
  },

  async getPostmanDiff(flag_name?: string): Promise<any> {
    return apiFetch('/api/sandbox/postman', {
      method: 'POST',
      body: JSON.stringify({
        target_url: 'http://127.0.0.1:8200',
        endpoint: '/payment',
        flag_name: flag_name || 'payment_auth_required',
        environment: 'production',
      }),
    })
  },

  async getExperiments(environment?: string): Promise<ExperimentGuardResponse> {
    const q = environment ? `?environment=${encodeURIComponent(environment)}` : ''
    return apiFetch(`/api/experiments${q}`)
  },

  async getFlowMermaid(environment: string = 'production'): Promise<{
    mermaid: string
    meta: any
    node_index: Record<string, any>
  }> {
    return apiFetch(`/api/flow/mermaid?environment=${encodeURIComponent(environment)}`)
  },

  async getAttackSurfaceMermaid(focus?: string, category?: string): Promise<{
    mermaid: string
    meta: any
    node_index: Record<string, any>
  }> {
    const params = new URLSearchParams()
    if (focus) params.set('focus', focus)
    if (category) params.set('category', category)
    const qs = params.toString() ? `?${params.toString()}` : ''
    return apiFetch(`/api/attack-surface/mermaid${qs}`)
  },

  async getConstellationMermaid(): Promise<{
    mermaid: string
    meta: any
    node_index: Record<string, any>
  }> {
    return apiFetch('/api/constellation/mermaid')
  },

  async getArchitectureMermaid(): Promise<{
    mermaid: string
    meta: any
    node_index: Record<string, any>
  }> {
    return apiFetch('/api/architecture/mermaid')
  },
}
