import React, { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { AIChatCitation, AISuggestion } from '../types'
import { PageHelpButton } from '../components/HelpAndGlossary'
import { GlassPanel, MonoLabel, CodeRef } from '../ui'
import {
  Send,
  FileCode,
  ShieldAlert,
  Sparkles,
  Bot,
  User as UserIcon,
} from 'lucide-react'

interface Message {
  id: string
  sender: 'user' | 'assistant'
  text: string
  citations?: AIChatCitation[]
  mode?: 'groq' | 'ollama' | 'template_fallback'
  action_note?: string
}

interface AIChatProps {
  onCitationClick?: (flag: string, file: string, line: number) => void
}

export const AIChat: React.FC<AIChatProps> = ({ onCitationClick }) => {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: 'welcome',
      sender: 'assistant',
      text: 'Greetings. I am the FlagAtlas Security Copilot. I analyze your Flagsmith feature flag inventory, AST code references, and policies using cloud Groq AI or deterministic AST templates. What feature flag or security perimeter question can I assist you with?',
      mode: 'template_fallback',
    },
  ])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [aiHealth, setAiHealth] = useState<any>(null)
  const [suggestions, setSuggestions] = useState<AISuggestion[]>([])

  useEffect(() => {
    api
      .getAIHealth()
      .then((h) => setAiHealth(h))
      .catch(() => {})

    api
      .getAISuggestions()
      .then((res) => setSuggestions(res.suggestions || []))
      .catch(() => {})
  }, [])

  const handleSend = async (questionText?: string) => {
    const q = (questionText || input).trim()
    if (!q || loading) return

    const userMsg: Message = {
      id: `user-${Date.now()}`,
      sender: 'user',
      text: q,
    }
    setMessages((prev) => [...prev, userMsg])
    setInput('')
    setLoading(true)

    try {
      const res = await api.askAI(q)
      const assistantMsg: Message = {
        id: `ai-${Date.now()}`,
        sender: 'assistant',
        text: res.answer,
        citations: res.citations,
        mode: res.mode,
        action_note: res.action_note,
      }
      setMessages((prev) => [...prev, assistantMsg])
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        {
          id: `ai-err-${Date.now()}`,
          sender: 'assistant',
          text: `Error processing question: ${err.message}`,
          mode: 'template_fallback',
        },
      ])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-4 flex flex-col h-[calc(100vh-10rem)]">
      {/* Header and Health Badge */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <MonoLabel text="AI COPILOT INTELLIGENCE" coordinate="COPILOT-007 / GROQ" accent />
          </div>
          <h1 className="text-3xl font-serif font-bold tracking-tight text-[#EAF0FF] flex items-center space-x-2.5 mt-1">
            <Bot className="w-7 h-7 text-purple-400" />
            <span>AI Copilot & Code Intelligence</span>
          </h1>
          <p className="text-xs font-mono text-[#8FA0C4] mt-1">
            Groq Cloud API with BM25 retrieval and deterministic AST citations. Strictly read-only; cannot mutate production states.
          </p>
        </div>

        <div className="flex items-center space-x-2">
          <PageHelpButton tabId="ai" />
          {aiHealth && (
            <div className="flex items-center space-x-2 text-xs font-mono">
              <span
                className={`px-3 py-1 rounded-xl border flex items-center space-x-2 ${
                  aiHealth.mode === 'groq' || aiHealth.mode === 'ollama'
                    ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30'
                    : 'bg-[#111833] text-indigo-300 border-white/10'
                }`}
              >
                <span
                  className={`w-2 h-2 rounded-full ${
                    aiHealth.mode === 'groq' || aiHealth.mode === 'ollama' ? 'bg-emerald-400 animate-pulse' : 'bg-indigo-400'
                  }`}
                />
                <span>
                  {aiHealth.mode === 'groq' || aiHealth.mode === 'ollama'
                    ? `Groq AI: ${aiHealth.model || aiHealth.groq_model || aiHealth.ollama_model || 'qwen/qwen3.8-27b'}`
                    : 'Template Fallback (Groq Offline)'}
                </span>
              </span>
            </div>
          )}
        </div>
      </div>

      {/* Read-Only Safety Banner */}
      <GlassPanel className="p-3.5 border-purple-500/20 bg-purple-500/5 flex items-start space-x-3">
        <ShieldAlert className="w-4 h-4 text-purple-400 shrink-0 mt-0.5" />
        <p className="text-xs font-mono text-slate-300 leading-relaxed">
          <strong className="text-purple-300">Strict Read-Only Guardrail:</strong> FlagAtlas AI cannot directly mutate Flagsmith feature flags.
          All remediation suggestions require human preview, approval of exact diff-hash, and application via the Action Service.
        </p>
      </GlassPanel>

      {/* Main Chat Container */}
      <GlassPanel className="flex-1 flex flex-col overflow-hidden border-white/8 bg-[#06080F]/90 shadow-2xl">
        {/* Messages Stream */}
        <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-4">
          {messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex flex-col ${
                msg.sender === 'user' ? 'items-end' : 'items-start'
              }`}
            >
              <div
                className={`max-w-2xl rounded-2xl p-4 text-xs leading-relaxed space-y-2.5 font-sans ${
                  msg.sender === 'user'
                    ? 'bg-gradient-to-r from-amber-500 to-orange-500 text-white shadow-lg'
                    : 'bg-[#0B1020] border border-white/10 text-slate-200 shadow-md'
                }`}
              >
                {/* Header with icon */}
                <div className="flex items-center gap-1.5 text-[10px] font-mono text-slate-400 mb-1">
                  {msg.sender === 'user' ? (
                    <>
                      <UserIcon className="w-3 h-3 text-white" />
                      <span className="text-white/80">OPERATOR</span>
                    </>
                  ) : (
                    <>
                      <Bot className="w-3 h-3 text-purple-400" />
                      <span className="text-purple-300">FLAGATLAS COPILOT</span>
                    </>
                  )}
                </div>

                {/* Content */}
                <div className="whitespace-pre-wrap">{msg.text}</div>

                {/* Mode Tag */}
                {msg.mode && (
                  <div className="pt-2 text-[10px] text-slate-500 font-mono flex items-center justify-between border-t border-white/5">
                    <span>
                      {msg.mode === 'groq' || msg.mode === 'ollama'
                        ? `Model: ${aiHealth?.model || aiHealth?.groq_model || aiHealth?.ollama_model || 'Groq AI'}`
                        : 'Mode: Deterministic Template Engine (Demo Output - Zero AI Dependency)'}
                    </span>
                  </div>
                )}

                {/* Citations Pill Box */}
                {msg.citations && msg.citations.length > 0 && (
                  <div className="pt-2 border-t border-white/5 space-y-1.5">
                    <span className="text-[10px] font-mono uppercase text-slate-400 flex items-center space-x-1">
                      <FileCode className="w-3 h-3 text-cyan-400" />
                      <span>AST Code References:</span>
                    </span>
                    <div className="flex flex-wrap gap-1.5">
                      {msg.citations.map((c, idx) => (
                        <CodeRef
                          key={idx}
                          file={c.file}
                          line={c.line}
                          onClick={() => onCitationClick && onCitationClick(c.flag, c.file, c.line)}
                        />
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          ))}

          {loading && (
            <div className="flex items-center space-x-2 text-xs font-mono text-cyan-400 p-2">
              <div className="w-2 h-2 rounded-full bg-cyan-400 animate-ping" />
              <span>Analyzing code and flag state with local AI...</span>
            </div>
          )}
        </div>

        {/* Suggestion Quick Chips */}
        {suggestions.length > 0 && (
          <div className="px-4 py-2.5 bg-[#0B1020]/90 border-t border-white/8 flex items-center space-x-2 overflow-x-auto scrollbar-none text-xs font-mono">
            <Sparkles className="w-3.5 h-3.5 text-amber-400 shrink-0" />
            <span className="text-slate-500 font-semibold shrink-0">Try asking:</span>
            {suggestions.slice(0, 4).map((sug) => (
              <button
                key={sug.id}
                onClick={() => handleSend(`Explain flag ${sug.flag_name}`)}
                className="px-2.5 py-1 rounded-lg bg-white/5 hover:bg-white/10 text-slate-300 border border-white/5 whitespace-nowrap transition-colors"
              >
                Explain {sug.flag_name}
              </button>
            ))}
          </div>
        )}

        {/* Input Bar */}
        <div className="p-3.5 bg-[#06080F] border-t border-white/8 flex items-center space-x-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleSend()}
            placeholder="Ask about any feature flag, code reference, or policy..."
            className="flex-1 bg-[#0B1020] border border-white/10 rounded-xl px-4 py-2.5 text-xs font-mono text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-cyan-400/50"
          />
          <button
            onClick={() => handleSend()}
            disabled={loading || !input.trim()}
            className="px-4 py-2.5 bg-gradient-to-r from-amber-500 to-orange-500 hover:from-amber-400 hover:to-orange-400 disabled:opacity-40 text-white rounded-xl text-xs font-mono font-semibold flex items-center space-x-1.5 transition-all shadow-lg shadow-orange-950/40 cursor-pointer"
          >
            <Send className="w-3.5 h-3.5" />
            <span>Send</span>
          </button>
        </div>
      </GlassPanel>
    </div>
  )
}
