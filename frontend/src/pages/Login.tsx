import React, { useState } from 'react'
import { api } from '../api/client'
import { GlassPanel, MonoLabel } from '../ui'
import { Shield, Lock, User, AlertTriangle, KeyRound, Compass, CheckCircle2 } from 'lucide-react'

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
    <div className="min-h-screen bg-[#06080F] bg-graticule flex items-center justify-center p-4 sm:p-6 lg:p-8">
      {/* Ambient Radial Highlights */}
      <div className="fixed top-1/4 left-1/4 w-96 h-96 bg-cyan-500/10 rounded-full blur-3xl pointer-events-none" />
      <div className="fixed bottom-1/4 right-1/4 w-96 h-96 bg-amber-500/10 rounded-full blur-3xl pointer-events-none" />

      <div className="w-full max-w-4xl grid grid-cols-1 lg:grid-cols-12 rounded-3xl glass-panel-elevated border border-white/10 overflow-hidden shadow-2xl relative z-10">
        {/* Left Side: Brand & Spatial Cartography Narrative */}
        <div className="lg:col-span-6 p-8 sm:p-12 bg-gradient-to-br from-[#0B1020] via-[#111833] to-[#06080F] border-b lg:border-b-0 lg:border-r border-white/8 flex flex-col justify-between space-y-8">
          <div>
            <div className="flex items-center gap-3 mb-6">
              <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-cyan-500 via-indigo-600 to-amber-500 p-[1px] shadow-lg shadow-cyan-950/50">
                <div className="w-full h-full bg-[#06080F] rounded-[11px] flex items-center justify-center">
                  <img src="/3d-icons/compass.svg" alt="" className="w-6 h-6 object-contain" />
                </div>
              </div>
              <div>
                <h1 className="text-xl font-serif font-bold text-[#EAF0FF]">FlagAtlas</h1>
                <span className="text-[10px] font-mono text-[#E8B04B]">CONTROL PLANE V6</span>
              </div>
            </div>

            <h2 className="text-3xl font-serif text-[#EAF0FF] font-medium leading-tight">
              Every flag, <br />
              <span className="italic text-[#E8B04B]">cryptographically charted.</span>
            </h2>
            <p className="mt-3 text-xs font-mono text-[#8FA0C4] leading-relaxed">
              Continuous runtime security, automated detect-and-revert enforcement, and tamper-evident SHA-256 ledger chains for self-hosted Flagsmith.
            </p>
          </div>

          <div className="space-y-3 pt-6 border-t border-white/8 text-xs font-mono text-slate-300">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
              <span>Immutable hash-chained action ledger</span>
            </div>
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-cyan-400 shrink-0" />
              <span>AST code scanner & route gate verification</span>
            </div>
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-[#E8B04B] shrink-0" />
              <span>100% offline local AI agent (Ollama)</span>
            </div>
          </div>
        </div>

        {/* Right Side: Authentication Form */}
        <div className="lg:col-span-6 p-8 sm:p-12 flex flex-col justify-center bg-[#06080F]/60">
          <div className="mb-6">
            <MonoLabel text="PERIMETER ACCESS GATE" coordinate="AUTH-000 / BCRYPT" accent />
            <h3 className="text-2xl font-serif font-bold text-[#EAF0FF] mt-1">Operator Sign In</h3>
            <p className="text-xs font-mono text-slate-400 mt-1">
              Enter authorized administrator credentials.
            </p>
          </div>

          <form className="space-y-5" onSubmit={handleSubmit}>
            {error && (
              <div className="p-3 bg-rose-500/10 border border-rose-500/20 rounded-xl text-rose-300 text-xs font-mono flex items-start space-x-2">
                <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
                <span>{error}</span>
              </div>
            )}

            <div className="space-y-1.5">
              <label className="block text-[11px] font-mono text-[#8FA0C4] uppercase tracking-wider">
                Administrator Username
              </label>
              <div className="relative">
                <User className="h-4 w-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  type="text"
                  name="username"
                  required
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  className="w-full pl-9 pr-3 py-2.5 text-xs font-mono bg-[#0B1020] border border-white/10 rounded-xl text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-cyan-400/50"
                  placeholder="Enter username"
                  autoFocus
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <label className="block text-[11px] font-mono text-[#8FA0C4] uppercase tracking-wider">
                Master Password
              </label>
              <div className="relative">
                <Lock className="h-4 w-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  type="password"
                  name="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full pl-9 pr-3 py-2.5 text-xs font-mono bg-[#0B1020] border border-white/10 rounded-xl text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-cyan-400/50"
                  placeholder="Enter password"
                />
              </div>
              <p className="text-[10px] font-mono text-slate-500 pt-1">
                Constant-time bcrypt verification • 5 attempts / min rate limited
              </p>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-3 bg-gradient-to-r from-amber-500 via-orange-500 to-pink-500 hover:from-amber-400 hover:to-pink-400 text-white font-mono text-xs font-semibold rounded-xl shadow-lg shadow-orange-950/40 transition-all flex items-center justify-center space-x-2 cursor-pointer disabled:opacity-50"
            >
              {loading ? (
                <span>Verifying Hash...</span>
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
