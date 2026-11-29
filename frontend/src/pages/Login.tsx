import React, { useState } from 'react'
import { api } from '../api/client'
import { MonoLabel } from '../ui'
import { Lock, User, AlertTriangle, KeyRound, CheckCircle2 } from 'lucide-react'

interface LoginProps {
  onLoginSuccess: (user: { username: string; role: string }) => void
}

export const Login: React.FC<LoginProps> = ({ onLoginSuccess }) => {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setError(null)

    try {
      const data = await api.login({ username, password })
      onLoginSuccess({ username: (data as any).username || username, role: 'admin' })
    } catch (err: any) {
      setError(err.message || 'Authentication failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-[#0B0D14] bg-graticule flex items-center justify-center p-4 sm:p-6 lg:p-8">
      <div className="w-full max-w-4xl grid grid-cols-1 lg:grid-cols-12 rounded-2xl glass-panel-elevated overflow-hidden">
        {/* Left Side: Brand & Spatial Cartography Narrative */}
        <div className="lg:col-span-6 p-8 sm:p-10 bg-[#11141C] border-b lg:border-b-0 lg:border-r border-white/8 flex flex-col justify-between space-y-8">
          <div>
            <div className="flex items-center gap-3 mb-6">
              <div className="w-10 h-10 rounded-xl bg-white/95 border border-white/15 flex items-center justify-center p-0.5 overflow-hidden shrink-0">
                <img src="/flagatlas-icon.png" alt="FlagAtlas Shield Logo" className="w-full h-full object-contain" />
              </div>
              <div>
                <h1 className="text-lg font-serif font-medium text-[#EEF0F5]">FlagAtlas</h1>
                <span className="text-xs font-mono text-[#2DD4BF]">Control plane v6</span>
              </div>
            </div>

            <h2 className="text-3xl font-serif text-[#EEF0F5] font-normal leading-[1.15]">
              Every flag, <br />
              <span className="text-[#2DD4BF]">cryptographically charted</span>
            </h2>
            <p className="mt-3 text-xs font-mono text-[#A3A9B8] leading-relaxed">
              Continuous runtime security, automated detect-and-revert enforcement, and tamper-evident SHA-256 ledger chains for self-hosted Flagsmith.
            </p>
          </div>

          <div className="space-y-3 pt-6 border-t border-white/8 text-xs font-mono text-[#A3A9B8]">
            <div className="flex items-center gap-2.5">
              <CheckCircle2 className="w-4 h-4 text-[#4CC38A] shrink-0" />
              <span>Immutable hash-chained action ledger</span>
            </div>
            <div className="flex items-center gap-2.5">
              <CheckCircle2 className="w-4 h-4 text-[#2DD4BF] shrink-0" />
              <span>AST code scanner &amp; route gate verification</span>
            </div>
            <div className="flex items-center gap-2.5">
              <CheckCircle2 className="w-4 h-4 text-[#E5A03D] shrink-0" />
              <span>100% offline local AI agent (Ollama)</span>
            </div>
          </div>
        </div>

        {/* Right Side: Authentication Form */}
        <div className="lg:col-span-6 p-8 sm:p-10 flex flex-col justify-center bg-[#0B0D14]">
          <div className="mb-6">
            <MonoLabel text="Perimeter access" coordinate="Auth / bcrypt" accent />
            <h3 className="text-2xl font-serif font-medium text-[#EEF0F5] mt-1">Operator Sign In</h3>
            <p className="text-xs font-mono text-[#A3A9B8] mt-1">
              Enter authorized administrator credentials.
            </p>
          </div>

          <form className="space-y-5" onSubmit={handleSubmit}>
            {error && (
              <div className="p-3 bg-[#E5484D]/10 border border-[#E5484D]/25 rounded-lg text-[#FCA5A5] text-xs font-mono flex items-start gap-2">
                <AlertTriangle className="w-4 h-4 text-[#E5484D] shrink-0 mt-0.5" />
                <span>{error}</span>
              </div>
            )}

            <div className="space-y-1.5">
              <label className="block text-xs font-mono text-[#A3A9B8]">
                Administrator username
              </label>
              <div className="relative">
                <User className="h-4 w-4 text-[#7A8296] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  type="text"
                  name="username"
                  required
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  className="w-full pl-9 pr-3 py-2.5 text-xs font-mono bg-[#11141C] border border-white/10 rounded-lg text-[#EEF0F5] placeholder:text-[#7A8296] focus:outline-none focus:border-[#2DD4BF]"
                  placeholder="Username"
                  autoFocus
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <label className="block text-xs font-mono text-[#A3A9B8]">
                Master password
              </label>
              <div className="relative">
                <Lock className="h-4 w-4 text-[#7A8296] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  type="password"
                  name="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full pl-9 pr-3 py-2.5 text-xs font-mono bg-[#11141C] border border-white/10 rounded-lg text-[#EEF0F5] placeholder:text-[#7A8296] focus:outline-none focus:border-[#2DD4BF]"
                  placeholder="Password"
                />
              </div>
              <p className="text-xs font-mono text-[#7A8296] pt-1">
                Constant-time bcrypt verification, 5 attempts / min rate limited
              </p>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="btn-3d-action w-full py-3 font-mono text-xs font-semibold rounded-lg flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
            >
              {loading ? (
                <span>Verifying credentials</span>
              ) : (
                <>
                  <KeyRound className="w-4 h-4" />
                  <span>Authenticate to Control Plane</span>
                </>
              )}
            </button>
          </form>
        </div>
      </div>
    </div>
  )
}
