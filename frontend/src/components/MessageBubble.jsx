export default function MessageBubble({ message, personaName }) {
  const isUser      = message.role === 'user'
  const isError     = message.role === 'error'
  const isAssistant = message.role === 'assistant'

  if (isError) {
    return (
      <div className="flex justify-center my-1">
        <span className="text-xs text-red-400 bg-red-950 px-3 py-1.5 rounded-full max-w-sm text-center">
          {message.content}
        </span>
      </div>
    )
  }

  return (
    <div className={`flex items-end gap-2 ${isUser ? 'flex-row-reverse' : 'flex-row'}`}>
      {isAssistant && (
        <div className="w-7 h-7 rounded-full bg-lila-dark border border-lila-muted flex items-center justify-center text-xs font-bold text-lila-primary flex-shrink-0 mb-1">
          {personaName.charAt(0).toUpperCase()}
        </div>
      )}
      <div className={`max-w-xs lg:max-w-md xl:max-w-lg px-4 py-2.5 rounded-2xl shadow-sm ${
        isUser ? 'bg-lila-primary text-white rounded-br-sm' : 'bg-gray-800 text-white rounded-bl-sm'
      }`}>
        <p className="text-sm whitespace-pre-wrap break-words leading-relaxed">{message.content}</p>
        {isAssistant && (
          <div className="flex items-center gap-2 mt-1">
            {message.sources > 0 && (
              <span className="text-xs text-lila-primary/50" title="History chunks used">📚 {message.sources}</span>
            )}
            {message.similarity != null && (
              <span className="text-xs text-gray-600">{(message.similarity * 100).toFixed(0)}%</span>
            )}
            <span className="text-xs text-gray-600 ml-auto">{new Date(message.ts).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
          </div>
        )}
        {isUser && (
          <p className="text-xs text-lila-light/50 mt-0.5 text-right">
            {new Date(message.ts).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} ✓✓
          </p>
        )}
      </div>
    </div>
  )
}
