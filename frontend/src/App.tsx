import { useEffect, useRef, useState } from 'react'
import { confirmRefund, postChat } from './api'
import AdminPanel from './components/AdminPanel'
import ChatPanel from './components/ChatPanel'
import type { ChatMessage, ChatResponse } from './types'

function newSessionId() {
  const existing = localStorage.getItem('agent-session-id')
  if (existing) return existing
  const id = crypto.randomUUID()
  localStorage.setItem('agent-session-id', id)
  return id
}

function now() {
  return new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
}

export default function App() {
  const [sessionId] = useState(newSessionId)
  const [tab, setTab] = useState<'chat' | 'admin'>('chat')
  const [messages, setMessages] = useState<ChatMessage[]>([
    { role: 'assistant', content: '你好，我是售后 Agent。可以帮你查订单、查物流，或处理退款申请。', time: now() },
  ])
  const [response, setResponse] = useState<ChatResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const idempotencyKeys = useRef<Record<string, string>>({})

  useEffect(() => {
    localStorage.setItem('agent-session-id', sessionId)
  }, [sessionId])

  const send = async (message: string) => {
    setLoading(true)
    setMessages((prev) => [...prev, { role: 'user', content: message, time: now() }])
    try {
      const result = await postChat(sessionId, message)
      setResponse(result)
      setMessages((prev) => [...prev, { role: 'assistant', content: result.reply, time: now() }])
    } catch (error) {
      const text = error instanceof Error ? error.message : '请求失败'
      setMessages((prev) => [...prev, { role: 'assistant', content: `出错了：${text}`, time: now() }])
    } finally {
      setLoading(false)
    }
  }

  const confirm = async (confirmed: boolean) => {
    if (!response?.proposal) return
    const proposalId = response.proposal.id
    if (!idempotencyKeys.current[proposalId]) {
      idempotencyKeys.current[proposalId] = crypto.randomUUID()
    }
    setLoading(true)
    try {
      const result = await confirmRefund(sessionId, proposalId, idempotencyKeys.current[proposalId], confirmed)
      setResponse(result)
      setMessages((prev) => [...prev, { role: 'assistant', content: result.reply, time: now() }])
      delete idempotencyKeys.current[proposalId]
    } catch (error) {
      const text = error instanceof Error ? error.message : '请求失败'
      setMessages((prev) => [...prev, { role: 'assistant', content: `确认失败：${text}`, time: now() }])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="brand">
          <span className="brand-mark">A</span>
          <div>
            <div className="brand-title">AI 客服与售后 Agent</div>
            <div className="brand-subtitle">LangGraph · 工具调用 · 业务规则 · 人工审批 · 状态管理</div>
          </div>
        </div>
        <nav className="tabs">
          <button className={tab === 'chat' ? 'active' : ''} onClick={() => setTab('chat')}>客服对话</button>
          <button className={tab === 'admin' ? 'active' : ''} onClick={() => setTab('admin')}>客服审核台</button>
        </nav>
      </header>

      <main className="app-main">
        {tab === 'chat'
          ? <ChatPanel messages={messages} response={response} loading={loading} onSend={(m) => void send(m)} onConfirm={(c) => void confirm(c)} />
          : <AdminPanel />}
      </main>

      <footer className="app-footer">
        Session {sessionId.slice(0, 8)} · 演示数据均为虚拟订单 · 无 API Key 时自动使用规则兜底
      </footer>
    </div>
  )
}
