import { useState, useRef } from 'react'

const Spinner = () => (
  <svg className="animate-spin h-4 w-4" fill="none" viewBox="0 0 24 24">
    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z"/>
  </svg>
)

export default function UploadPanel({ onUpload, selectedConversation }) {
  const [uploading, setUploading] = useState(false)
  const [merging,   setMerging]   = useState(false)
  const [status,    setStatus]    = useState(null)

  const uploadRef = useRef(null)
  const mergeRef  = useRef(null)

  const doUpload = async (file) => {
    setUploading(true)
    setStatus(null)
    const form = new FormData()
    form.append('file', file)
    try {
      const res  = await fetch('/api/upload', { method: 'POST', body: form })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Upload failed')
      setStatus({ type: 'ok', msg: `✅ ${data.message_count} messages · ${data.participants.join(', ')}` })
      onUpload()
    } catch (err) {
      setStatus({ type: 'error', msg: `❌ ${err.message}` })
    } finally {
      setUploading(false)
      if (uploadRef.current) uploadRef.current.value = ''
    }
  }

  const doMerge = async (file) => {
    if (!selectedConversation) return
    setMerging(true)
    setStatus(null)
    const form = new FormData()
    form.append('file', file)
    try {
      const res  = await fetch(`/api/conversations/${selectedConversation.id}/merge`, { method: 'POST', body: form })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Merge failed')
      setStatus({ type: 'ok', msg: `✅ Merged: +${data.new_messages_added} new messages (${data.total_messages} total)` })
      onUpload()
    } catch (err) {
      setStatus({ type: 'error', msg: `❌ ${err.message}` })
    } finally {
      setMerging(false)
      if (mergeRef.current) mergeRef.current.value = ''
    }
  }

  return (
    <div className="p-4 border-b border-lila-muted/30 space-y-2">
      <label className={`flex items-center justify-center gap-2 w-full py-2.5 rounded-xl text-sm font-medium cursor-pointer transition-all ${
        uploading ? 'bg-gray-700 text-gray-400 cursor-not-allowed' : 'bg-lila-primary hover:bg-lila-hover text-white'
      }`}>
        {uploading ? <><Spinner /> Processing…</> : <>📁 Upload chat (.txt / .csv)</>}
        <input ref={uploadRef} type="file" accept=".txt,.csv" className="hidden"
          onChange={e => { const f = e.target.files[0]; if (f) doUpload(f) }} disabled={uploading} />
      </label>

      {selectedConversation && (
        <label className={`flex items-center justify-center gap-2 w-full py-2 rounded-xl text-sm font-medium cursor-pointer transition-all border ${
          merging ? 'bg-gray-700 text-gray-400 cursor-not-allowed border-gray-700'
                  : 'bg-transparent border-lila-primary text-lila-primary hover:bg-lila-primary hover:text-white'
        }`}>
          {merging ? <><Spinner /> Merging…</> : <>🔗 Merge into selected</>}
          <input ref={mergeRef} type="file" accept=".txt,.csv" className="hidden"
            onChange={e => { const f = e.target.files[0]; if (f) doMerge(f) }} disabled={merging} />
        </label>
      )}

      {status && (
        <p className={`text-xs text-center leading-snug ${status.type === 'ok' ? 'text-lila-primary' : 'text-red-400'}`}>
          {status.msg}
        </p>
      )}

      <p className="text-xs text-gray-600 text-center">WhatsApp .txt · iMessage .csv</p>
    </div>
  )
}
