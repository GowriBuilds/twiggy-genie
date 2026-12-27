import { FormEvent, useState } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { api } from '../services/api';
import type { ChatMessage, ToolActivity } from '../types';

const SUGGESTIONS = [
  'Find open restaurants in my city',
  'Order something spicy under 300',
  'Something nice',
  'Show my current cart',
];

export function ChatPage() {
  const { aiConfigured, refreshCart } = useAuth();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);

  const sendMessage = async (text: string) => {
    const clean = text.trim();
    if (!clean || sending) return;
    setInput('');
    setSending(true);
    setMessages((prev) => [...prev, { role: 'user', content: clean }]);

    const tools: ToolActivity[] = [];
    let assistantText = '';
    let errText = '';

    try {
      await api.streamChat(clean, (event, data) => {
        if (event === 'tool_call') {
          tools.push({ tool: String(data.tool || ''), arguments: data.arguments as Record<string, unknown> });
        } else if (event === 'tool_result') {
          const last = tools[tools.length - 1];
          if (last) last.result = data.result;
        } else if (event === 'message') {
          assistantText += String(data.text || '');
        } else if (event === 'error') {
          errText = String(data.message || 'Agent error');
        }
      });

      if (errText) {
        setMessages((prev) => [...prev, { role: 'error', content: errText, tools }]);
      } else {
        setMessages((prev) => [...prev, { role: 'assistant', content: assistantText || 'Done.', tools }]);
      }
      await refreshCart();
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: 'error', content: err instanceof Error ? err.message : 'Chat failed' },
      ]);
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    sendMessage(input);
  };

  const handleClear = async () => {
    await api.clearConversation();
    setMessages([]);
  };

  return (
    <section className="card chat-box">
      <div className="between" style={{ marginBottom: '0.6rem' }}>
        <div>
          <h2 style={{ margin: 0 }}>Twiggy Genie AI</h2>
          <span className="muted">Uses the 8 MCP tools with server-side safety guardrails</span>
        </div>
        <button className="btn btn-sm" onClick={handleClear}>Clear Chat</button>
      </div>

      {!aiConfigured && (
        <div className="alert alert-warning" style={{ marginBottom: '0.6rem' }}>
          <code>GEMINI_API_KEY</code> is not configured in <code>backend/.env</code>. Set it and restart the backend to enable live Gemini chat. All REST and MCP ordering flows work without it.
        </div>
      )}

      <div className="chat-messages">
        {messages.length === 0 && (
          <div className="muted" style={{ textAlign: 'center', margin: 'auto' }}>
            <p>Ask Genie to discover safe dishes, build your cart, preview ETA, or track orders.</p>
            <div className="row" style={{ justifyContent: 'center' }}>
              {SUGGESTIONS.map((s) => (
                <button key={s} className="chip" onClick={() => sendMessage(s)}>{s}</button>
              ))}
            </div>
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`msg msg-${m.role}`}>
            <div>{m.content}</div>
            {m.tools && m.tools.length > 0 && (
              <div style={{ marginTop: '0.35rem' }}>
                {m.tools.map((t, j) => (
                  <span key={j} className="tool-pill">mcp:{t.tool}</span>
                ))}
              </div>
            )}
          </div>
        ))}
        {sending && <div className="msg msg-assistant muted">Thinking &amp; checking MCP tools...</div>}
      </div>

      <form onSubmit={handleSubmit} className="row">
        <input
          className="input"
          style={{ flex: 1 }}
          placeholder="Ask Twiggy Genie..."
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={sending}
        />
        <button className="btn btn-primary" type="submit" disabled={sending || !input.trim()}>
          Send
        </button>
      </form>
    </section>
  );
}
