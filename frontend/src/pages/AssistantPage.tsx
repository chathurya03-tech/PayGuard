import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import ReactMarkdown from 'react-markdown';
import { AlertTriangle, Bot, Plus, Send, Wrench } from 'lucide-react';
import api, { extractErrorMessage } from '../api/client';
import { useToast } from '../context/ToastContext';
import type { Conversation, ConversationMessage } from '../types/api';

const SUGGESTED_QUESTIONS = [
  'Why was this invoice flagged?',
  'Compare this invoice with its PO and goods receipts.',
  'Are there duplicate invoices for this vendor?',
  'Summarize all outstanding discrepancies.',
  'Which invoices are waiting for approval?',
];

export const AssistantPage: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const { pushToast } = useToast();
  const [status, setStatus] = useState<{ configured: boolean; model: string | null } | null>(null);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeId, setActiveId] = useState<string | null>(() => searchParams.get('conversation'));
  const [messages, setMessages] = useState<ConversationMessage[]>([]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);

  const loadConversations = async () => {
    try {
      const r = await api.get('/assistant/conversations');
      setConversations(r.data.data);
      if (!activeId && r.data.data.length > 0) setActiveId(r.data.data[0].id);
    } catch (err) {
      pushToast(extractErrorMessage(err), 'error');
    }
  };

  useEffect(() => {
    api.get('/assistant/status').then((r) => setStatus(r.data.data)).catch(() => {});
    loadConversations();
  }, []);

  useEffect(() => {
    if (activeId) {
      api
        .get(`/assistant/conversations/${activeId}`)
        .then((r) => setMessages(r.data.data))
        .catch((e) => pushToast(extractErrorMessage(e), 'error'));
    } else {
      setMessages([]);
    }
  }, [activeId]);

  const handleNewConversation = async () => {
    try {
      const r = await api.post('/assistant/conversations', { title: 'New Investigation' });
      const created: Conversation = r.data.data;
      setConversations((prev) => [created, ...prev]);
      setActiveId(created.id);
      setSearchParams({ conversation: created.id });
    } catch (err) {
      pushToast(extractErrorMessage(err), 'error');
    }
  };

  const handleSend = async (textOverride?: string) => {
    const content = (textOverride ?? input).trim();
    if (!content || sending) return;

    let convId = activeId;
    if (!convId) {
      try {
        const r = await api.post('/assistant/conversations', { title: content.slice(0, 60) });
        convId = r.data.data.id;
        setActiveId(convId);
        setConversations((prev) => [r.data.data, ...prev]);
      } catch (err) {
        pushToast(extractErrorMessage(err), 'error');
        return;
      }
    }

    setSending(true);
    if (!textOverride) setInput('');
    try {
      const r = await api.post(`/assistant/conversations/${convId}/messages`, { content });
      const { user_message, assistant_message } = r.data.data;
      setMessages((prev) => [...prev, user_message, assistant_message]);
    } catch (err) {
      pushToast(extractErrorMessage(err), 'error');
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="h-[calc(100vh-8rem)] flex flex-col gap-4">
      {status && !status.configured && (
        <div className="rounded-lg bg-amber-50 border border-amber-200 px-4 py-3 text-sm text-amber-900">
          <strong>LLM Assistant Not Configured:</strong> Set <code>OPENAI_API_KEY</code> and <code>OPENAI_MODEL</code> in <code>.env</code> to enable live tool-backed AI investigations.
        </div>
      )}

      <div className="flex-1 grid grid-cols-1 lg:grid-cols-4 gap-4 min-h-0">
        <div className="bg-white rounded-xl border border-slate-200 flex flex-col min-h-0">
          <div className="p-3 border-b border-slate-200 flex items-center justify-between">
            <span className="font-semibold text-sm text-slate-800">Investigations</span>
            <button
              type="button"
              onClick={handleNewConversation}
              className="inline-flex items-center gap-1 rounded-lg bg-brand-600 text-white px-2.5 py-1 text-xs font-medium"
            >
              <Plus className="h-3.5 w-3.5" /> New
            </button>
          </div>
          <div className="flex-1 overflow-y-auto divide-y divide-slate-100">
            {conversations.map((c) => (
              <button
                key={c.id}
                type="button"
                onClick={() => {
                  setActiveId(c.id);
                  setSearchParams({ conversation: c.id });
                }}
                className={`w-full text-left px-3 py-2.5 text-sm hover:bg-slate-50 ${
                  activeId === c.id ? 'bg-brand-50 border-l-2 border-brand-600' : ''
                }`}
              >
                <div className="font-medium text-slate-900 truncate">{c.title || 'Investigation'}</div>
                <div className="text-xs text-slate-400">
                  {c.invoice_id ? `Invoice #${c.invoice_id} · ` : ''}
                  {c.message_count} msgs
                </div>
              </button>
            ))}
          </div>
        </div>

        <div className="lg:col-span-3 bg-white rounded-xl border border-slate-200 flex flex-col min-h-0">
          <div className="px-5 py-3 border-b border-slate-200 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Bot className="h-5 w-5 text-brand-600" />
              <span className="font-semibold text-sm text-slate-900">LedgerPilot Investigation Assistant</span>
            </div>
            {status?.model && <span className="text-xs text-slate-400 font-mono">{status.model}</span>}
          </div>

          <div className="flex-1 overflow-y-auto p-5 space-y-4">
            {messages.length === 0 ? (
              <div className="py-10 text-center space-y-4">
                <p className="text-sm text-slate-500">
                  Ask a question. The assistant queries live PostgreSQL data via 9 allowlisted read-only tools.
                </p>
                <div className="flex flex-wrap justify-center gap-2">
                  {SUGGESTED_QUESTIONS.map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => handleSend(q)}
                      className="rounded-full border border-slate-300 bg-slate-50 hover:bg-slate-100 px-3.5 py-1.5 text-xs text-slate-700"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((m) => (
                <div key={m.id} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                  <div
                    className={`max-w-2xl rounded-xl px-4 py-3 text-sm space-y-2 ${
                      m.role === 'user'
                        ? 'bg-brand-600 text-white'
                        : 'bg-slate-50 border border-slate-200 text-slate-800'
                    }`}
                  >
                    <div className="prose prose-sm max-w-none">
                      <ReactMarkdown>{m.content}</ReactMarkdown>
                    </div>

                    {m.warnings && m.warnings.length > 0 && (
                      <div className="rounded bg-amber-50 border border-amber-200 px-2.5 py-1.5 text-xs text-amber-800 flex items-center gap-1.5">
                        <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                        <span>Warnings: {m.warnings.join(', ')}</span>
                      </div>
                    )}

                    {m.tool_trace && m.tool_trace.length > 0 && (
                      <details className="pt-2 border-t border-slate-200 text-xs">
                        <summary className="cursor-pointer text-slate-500 font-medium">
                          Tools used ({m.tool_trace.length})
                        </summary>
                        <div className="mt-1.5 flex flex-wrap gap-1.5">
                          {m.tool_trace.map((t) => (
                            <span
                              key={t.call_id}
                              className="inline-flex items-center gap-1 rounded bg-white border border-slate-200 px-2 py-0.5 text-[11px] font-mono text-slate-600"
                            >
                              <Wrench className="h-3 w-3 text-slate-400" />
                              {t.tool} ({t.duration_ms}ms)
                            </span>
                          ))}
                        </div>
                      </details>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSend();
            }}
            className="p-3 border-t border-slate-200 flex gap-2"
          >
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about an invoice, discrepancy, PO, or vendor..."
              disabled={sending}
              className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
            />
            <button
              type="submit"
              disabled={sending || !input.trim()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 hover:bg-brand-700 disabled:opacity-50 text-white px-4 py-2 text-sm font-medium"
            >
              <Send className="h-4 w-4" />
              {sending ? 'Thinking...' : 'Send'}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
