import { useState, useEffect } from 'react'
import UploadPanel from './components/UploadPanel'
import ChatWindow from './components/ChatWindow'

const API = '/api'

export default function App() {
  const [conversations, setConversations] = useState([])
  const [selected, setSelected]           = useState(null)
  const [persona, setPersona]             = useState('')
  const [loadingConvs, setLoadingConvs]   = useState(false)
  const [sidebarOpen, setSidebarOpen]     = useState(false)

  const fetchConversations = async () => {
    setLoadingConvs(true)
    try {
      const res  = await fetch(`${API}/conversations`)
      const data = await res.json()
      setConversations(data)
    } catch {
      console.error('Could not connect to backend')
    } finally {
      setLoadingConvs(false)
    }
  }

  useEffect(() => { fetchConversations() }, [])

  const selectConversation = (conv) => {
    setSelected(conv)
    const parts = conv.participants || []
    setPersona(parts[0] || '')
    setSidebarOpen(false)
  }

  const handleDelete = async (convId) => {
    if (!confirm('Delete this conversation?')) return
    await fetch(`${API}/conversations/${convId}`, { method: 'DELETE' })
    if (selected?.id === convId) setSelected(null)
    fetchConversations()
  }

  return (
    <div className="flex h-screen bg-gray-950 text-white overflow-hidden">

      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-black/60 z-20 sm:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <aside
        className={`
          fixed sm:relative z-30 sm:z-auto h-full
          w-80 bg-gray-900 flex flex-col border-r border-lila-muted/30 flex-shrink-0
          transition-transform duration-200 ease-in-out
          ${sidebarOpen ? 'translate-x-0' : '-translate-x-full sm:translate-x-0'}
        `}
      >
        <div className="p-4 bg-lila-darker border-b border-lila-muted/30 flex items-center justify-between">
          <div>
            <h1 className="text-lg font-bold text-lila-primary flex items-center gap-2">
              <span>💜</span> my-ex-but-faster
            </h1>
            <p className="text-xs text-lila-primary/50 mt-0.5">AI Persona Simulator · RAG + Ollama</p>
          </div>
          <button
            className="sm:hidden text-gray-400 hover:text-white p-1 text-xl leading-none"
            onClick={() => setSidebarOpen(false)}
          >
            ✕
          </button>
        </div>

        <UploadPanel
          onUpload={async () => {
            await fetchConversations()
            if (selected) {
              const res  = await fetch(`${API}/conversations`)
              const data = await res.json()
              const updated = data.find(c => c.id === selected.id)
              if (updated) setSelected(updated)
            }
          }}
          selectedConversation={selected}
        />

        <div className="flex-1 overflow-y-auto">
          <p className="text-xs text-lila-primary/40 px-4 py-2 uppercase tracking-widest">
            Conversations {loadingConvs && '⏳'}
          </p>
          {conversations.length === 0 && !loadingConvs && (
            <p className="text-xs text-gray-600 px-4">
              No conversations yet. Upload a WhatsApp .txt or iMessage .csv.
            </p>
          )}
          {conversations.map(conv => (
            <div
              key={conv.id}
              onClick={() => selectConversation(conv)}
              className={`group flex items-start gap-2 px-3 py-2.5 cursor-pointer transition-colors border-b border-lila-muted/20 ${
                selected?.id === conv.id ? 'bg-lila-dark' : 'hover:bg-lila-dark/50'
              }`}
            >
              <div className="w-10 h-10 rounded-full bg-lila-dark border border-lila-muted flex items-center justify-center text-lila-primary font-bold flex-shrink-0">
                {conv.filename.charAt(0).toUpperCase()}
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium truncate">{conv.filename}</p>
                <p className="text-xs text-lila-primary truncate">{conv.participants?.join(' · ')}</p>
                <p className="text-xs text-gray-500">{conv.message_count} messages</p>
              </div>
              <button
                onClick={e => { e.stopPropagation(); handleDelete(conv.id) }}
                className="opacity-0 group-hover:opacity-100 text-gray-600 hover:text-red-400 text-xs transition-opacity p-1"
              >🗑</button>
            </div>
          ))}
        </div>
      </aside>

      <main className="flex-1 flex flex-col overflow-hidden min-w-0">
        {selected ? (
          <>
            <div className="bg-lila-darker px-3 sm:px-4 py-3 border-b border-lila-muted/30 flex items-center gap-2 sm:gap-3">
              <button
                className="sm:hidden text-lila-primary/70 hover:text-lila-primary flex-shrink-0"
                onClick={() => setSidebarOpen(true)}
              >
                <svg viewBox="0 0 24 24" className="w-6 h-6 fill-current">
                  <path d="M3 18h18v-2H3v2zm0-5h18v-2H3v2zm0-7v2h18V6H3z"/>
                </svg>
              </button>
              <div className="w-9 h-9 rounded-full bg-lila-muted flex items-center justify-center font-bold text-white flex-shrink-0">
                {persona.charAt(0).toUpperCase()}
              </div>
              <div className="flex-1 min-w-0">
                <p className="font-semibold text-lila-primary truncate">{persona}</p>
                <p className="text-xs text-lila-primary/50 hidden sm:block">Simulated with Ollama · RAG active</p>
              </div>
              <div className="flex items-center gap-1 sm:gap-2 flex-shrink-0">
                <span className="text-xs text-gray-500 hidden sm:inline">Simulate:</span>
                <select
                  value={persona}
                  onChange={e => setPersona(e.target.value)}
                  className="bg-gray-800 text-white text-xs sm:text-sm rounded-lg px-2 py-1 border border-lila-muted/40 focus:outline-none focus:border-lila-primary max-w-28 sm:max-w-none"
                >
                  {selected.participants?.map(p => (
                    <option key={p} value={p}>{p}</option>
                  ))}
                </select>
              </div>
            </div>
            <ChatWindow conversationId={selected.id} personaName={persona} api={API} />
          </>
        ) : (
          <div className="flex-1 flex items-center justify-center bg-gray-950">
            <div className="text-center text-gray-600 px-6">
              <button
                className="sm:hidden mb-6 flex items-center gap-2 mx-auto text-lila-primary/70 border border-lila-muted/40 rounded-xl px-4 py-2 text-sm"
                onClick={() => setSidebarOpen(true)}
              >
                <svg viewBox="0 0 24 24" className="w-5 h-5 fill-current">
                  <path d="M3 18h18v-2H3v2zm0-5h18v-2H3v2zm0-7v2h18V6H3z"/>
                </svg>
                Open conversations
              </button>
              <p className="text-7xl mb-6">💜</p>
              <p className="text-2xl font-light mb-2 text-lila-primary/70">my-ex-but-faster</p>
              <p className="text-sm">Upload a WhatsApp export (.txt) or iMessage CSV (.csv)<br />and start chatting with the simulated persona</p>
              <div className="mt-6 text-xs text-gray-700 space-y-1">
                <p>📱 WhatsApp → Chat → ⋮ → Export chat (without media)</p>
                <p>💬 iMessage CSV columns: date, sender, message</p>
                <p>🔗 Upload both and use <em>Merge into selected</em> to combine them</p>
                <p>⚡ Powered by Ollama + ChromaDB + RAG</p>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  )
}
