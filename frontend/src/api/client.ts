import type {
  ActionPreviewRequest,
  ActionPreviewResponse,
  AIChatResponse,
  AISuggestion,
  AttackSurfaceResponse,
  FlagDossier,
  FlagItem,
  FlowEdge,
  FlowNode,
  Incident,
  LedgerEntry,
  LedgerVerifyResult,
  LeakFinding,
  PolicyViolation,
} from '../types'

const BASE_URL = ''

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

  // Flags & Inventory
  async getFlags(): Promise<{ flags: FlagItem[]; count: number }> {
    return apiFetch('/api/flags')
  },

  async getFlagDossier(name: string): Promise<FlagDossier> {
    return apiFetch(`/api/flags/${encodeURIComponent(name)}/dossier`)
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

  async verifyLedger(): Promise<LedgerVerifyResult> {
    return apiFetch('/api/ledger/verify')
  },

  // Leaks
  async getLeaks(): Promise<{ findings: LeakFinding[]; summary: Record<string, number> }> {
    return apiFetch('/api/leaks')
  },

  // Policies
  async getPolicyViolations(): Promise<{ violations: PolicyViolation[]; active_rules: any[] }> {
    return apiFetch('/api/policies/violations')
  },

  // Action Service (Hero Workflow)
  async previewAction(req: ActionPreviewRequest): Promise<ActionPreviewResponse> {
    return apiFetch('/api/actions/preview', {
      method: 'POST',
      body: JSON.stringify(req),
    })
  },

  async approveAction(token: string, diff_hash: string): Promise<{ approved: boolean; token: string }> {
    return apiFetch('/api/actions/approve', {
      method: 'POST',
      body: JSON.stringify({ token, diff_hash }),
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
      body: JSON.stringify({ token, diff_hash }),
    })
  },

  async undoAction(token: string): Promise<{ status: string; restored_seq: number }> {
    return apiFetch('/api/actions/undo', {
      method: 'POST',
      body: JSON.stringify({ token }),
    })
  },

  // Flow Routes
  async getFlowRoutes(): Promise<{ nodes: FlowNode[]; edges: FlowEdge[] }> {
    return apiFetch('/api/flow/routes')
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
    mode: 'ollama' | 'template_fallback'
    ollama_base_url: string
    ollama_model: string
    ollama_reachable: boolean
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

  // Self Flags (Module toggles)
  async getSelfFlags(): Promise<Record<string, boolean>> {
    const data = await apiFetch<any>('/api/self-flags')
    const result: Record<string, boolean> = {}
    if (data && typeof data === 'object') {
      if (data.flags && typeof data.flags === 'object') {
        for (const [k, v] of Object.entries(data.flags)) {
          result[k] = typeof v === 'object' && v !== null ? (v as any).enabled !== false : Boolean(v)
        }
      }
      for (const [k, v] of Object.entries(data)) {
        if (k !== 'flags') {
          result[k] = typeof v === 'object' && v !== null ? (v as any).enabled !== false : Boolean(v)
        }
      }
    }
    return result
  },

  // Collector Sync
  async syncCollector(): Promise<{ status: string; synced_flags: number; timestamp: string }> {
    return apiFetch('/api/collector/sync', { method: 'POST' })
  },

  // P2: Lab, Gatekeeper, Preview, Postman
  async runSandbox(payload: { scenario: string; flag_name?: string }): Promise<any> {
    return apiFetch('/api/sandbox/run', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  async checkMigrationGate(): Promise<{
    status: 'pass' | 'block' | 'warn'
    unapplied_migrations: string[]
    message: string
  }> {
    return apiFetch('/api/migrations/check')
  },

  async toggleStagingPreview(flag_name: string): Promise<any> {
    return apiFetch('/api/preview/staging-toggle', {
      method: 'POST',
      body: JSON.stringify({ flag_name }),
    })
  },

  async getPostmanDiff(flag_name?: string): Promise<any> {
    const q = flag_name ? `?flag_name=${encodeURIComponent(flag_name)}` : ''
    return apiFetch(`/api/postman/diff${q}`)
  },
}
