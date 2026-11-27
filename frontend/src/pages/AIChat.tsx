import React, { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { AIChatCitation, AISuggestion } from '../types'
import { PageHelpButton } from '../components/HelpAndGlossary'
import {
  Cpu,
  Send,
  AlertCircle,
  FileCode,
  ShieldAlert,
  Sparkles,
  CheckCircle2,
  Terminal,
  Info,
} from 'lucide-react'

interface Message {
  id: string
  sender: 'user' | 'assistant'
  text: string
  citations?: AIChatCitation[]
  mode?: 'ollama' | 'template_fallback'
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
      text: 'Hello! I am the FlagAtlas Local Security Copilot. I analyze your Flagsmith feature flag inventory, AST code references, and policies. How can I help you understand your flags today?',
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
    <div className="space-y-4 flex flex-col h-[calc(100vh-12rem)]">
      {/* Header and Health Badge */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center space-x-2">
            <Cpu className="w-6 h-6 text-indigo-400" />
            <span>AI Copilot & Code Intelligence</span>
          </h1>
          <p className="text-xs text-slate-400 mt-0.5">
            Local Ollama with BM25 retrieval and deterministic AST citations. Strictly read-only.
          </p>
        </div>

        <div className="flex items-center space-x-2">
          <PageHelpButton tabId="ai" />
          {aiHealth && (
            <div className="flex items-center space-x-2 text-xs">
              <span
                className={`px-2.5 py-1 rounded-full border font-semibold flex items-center space-x-1.5 ${
                  aiHealth.mode === 'ollama'
                    ? 'bg-emerald-950 text-emerald-300 border-emerald-800'
                    : 'bg-indigo-950 text-indigo-300 border-indigo-800'
                }`}
              >
                <span
                  className={`w-2 h-2 rounded-full ${
                    aiHealth.mode === 'ollama' ? 'bg-emerald-400 animate-pulse' : 'bg-indigo-400'
                  }`}
                />
                <span>
                  {aiHealth.mode === 'ollama' ? `Local LLM: ${aiHealth.ollama_model}` : 'Template fallback (Ollama offline)'}
                </span>
              </span>
            </div>
          )}
        </div>
      </div>

      {/* Read-Only Safety Banner */}
      <div className="p-3 bg-indigo-950/40 border border-indigo-800/80 rounded-lg text-xs text-indigo-200 flex items-start space-x-2">
        <ShieldAlert className="w-4 h-4 text-indigo-400 shrink-0 mt-0.5" />
        <div>
          <span className="font-semibold">Strict Read-Only Guarantee:</span>
          <span className="opacity-90 ml-1">
            FlagAtlas AI cannot mutate Flagsmith feature flag states. All state changes require human preview, approval of SHA-256 diff hash, and application through the Action Service.
          </span>
        </div>
      </div>

      {/* Main Chat Container */}
      <div className="flex-1 bg-slate-900 rounded-xl border border-slate-800 flex flex-col overflow-hidden shadow-2xl">
        {/* Messages Stream */}
        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex flex-col ${
                msg.sender === 'user' ? 'items-end' : 'items-start'
              }`}
            >
              <div
                className={`max-w-2xl rounded-xl p-3.5 text-xs leading-relaxed space-y-2 ${
                  msg.sender === 'user'
                    ? 'bg-cyan-600 text-white rounded-br-none shadow-md'
                    : 'bg-slate-950 border border-slate-800 text-slate-200 rounded-bl-none shadow-md'
                }`}
              >
                {/* Content */}
                <div className="whitespace-pre-wrap">{msg.text}</div>

                {/* Mode Tag */}
                {msg.mode && (
                  <div className="pt-1 text-[10px] text-slate-500 font-mono flex items-center justify-between border-t border-slate-800/60">
                    <span>
                      {msg.mode === 'ollama'
                        ? `Local LLM: ${aiHealth?.ollama_model || 'Ollama'}`
                        : 'Template fallback (Ollama offline)'}
                    </span>
                  </div>
                )}

                {/* Citations Pill Box */}
                {msg.citations && msg.citations.length > 0 && (
                  <div className="pt-2 border-t border-slate-800 space-y-1">
                    <span className="text-[10px] font-bold uppercase text-slate-400 flex items-center space-x-1">
                      <FileCode className="w-3 h-3 text-cyan-400" />
                      <span>AST Code Citations:</span>
                    </span>
                    <div className="flex flex-wrap gap-1.5">
                      {msg.citations.map((c, idx) => (
                        <button
                          key={idx}
                          onClick={() => onCitationClick && onCitationClick(c.flag, c.file, c.line)}
                          className="px-2 py-0.5 rounded bg-slate-900 hover:bg-slate-800 text-cyan-300 font-mono text-[10px] border border-cyan-800/60 transition"
                        >
                          {c.file}:{c.line}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          ))}

          {loading && (
            <div className="flex items-center space-x-2 text-xs text-slate-400">
              <div className="w-2 h-2 rounded-full bg-cyan-400 animate-ping" />
              <span>Analyzing flag evidence with local AI...</span>
            </div>
          )}
        </div>

        {/* Suggestion Quick Chips */}
        {suggestions.length > 0 && (
          <div className="px-4 py-2 bg-slate-950 border-t border-slate-800 flex items-center space-x-2 overflow-x-auto scrollbar-none text-[11px]">
            <Sparkles className="w-3.5 h-3.5 text-amber-400 shrink-0" />
            <span className="text-slate-500 font-semibold shrink-0">Try asking:</span>
            {suggestions.slice(0, 4).map((sug) => (
              <button
                key={sug.id}
                onClick={() => handleSend(`Explain flag ${sug.flag_name}`)}
                className="px-2.5 py-1 rounded bg-slate-900 hover:bg-slate-800 text-slate-300 border border-slate-800 whitespace-nowrap transition"
              >
                Explain {sug.flag_name}
              </button>
            ))}
          </div>
        )}

        {/* Input Bar */}
        <div className="p-3 bg-slate-950 border-t border-slate-800 flex items-center space-x-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleSend()}
            placeholder="Ask about any feature flag, code reference, or policy..."
            className="flex-1 bg-slate-900 border border-slate-700 rounded-lg px-3.5 py-2.5 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-cyan-500"
          />
          <button
            onClick={() => handleSend()}
            disabled={loading || !input.trim()}
            className="px-4 py-2.5 bg-gradient-to-r from-cyan-600 to-indigo-600 hover:from-cyan-500 hover:to-indigo-500 disabled:opacity-50 text-white rounded-lg text-xs font-semibold flex items-center space-x-1.5 transition shadow"
          >
            <Send className="w-3.5 h-3.5" />
            <span>Send</span>
          </button>
        </div>
      </div>
    </div>
  )
}
