import { useEffect, useRef, useState } from 'react'
import type { ChatMessage, ChatResponse } from '../types'
import RefundProposalCard from './RefundProposalCard'
import ToolTrace from './ToolTrace'

type Props = {
  messages: ChatMessage[]
  response: ChatResponse | null
  loading: boolean
  onSend: (message: string) => void
  onConfirm: (confirmed: boolean) => void
}

const QUICK_PROMPTS = [
  '我的订单 OD202412001 到哪了？',
  '我想退款',
  '订单 OD202412001 想退款',
  '订单 OD202412003 想退款',
  '订单 OD202412002 申请退款',
]

export default function ChatPanel({ messages, response, loading, onSend, onConfirm }: Props) {
  const [input, setInput] = useState('')
  const endRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, response])

  const submit = () => {
    const value = input.trim()
    if (!value || loading) return
    onSend(value)
    setInput('')
  }

  const order = response?.context?.order
  const logistics = response?.context?.logistics
  const eligibility = response?.context?.eligibility
  const showProposal = response?.proposal && response?.state === 'AWAIT_USER_CONFIRM'

  return (
    <div className="chat-panel">
      <div className="chat-header">
        <div>
          <div className="chat-title">售后 Agent</div>
          <div className="chat-subtitle">订单咨询 · 物流查询 · 退款申请</div>
        </div>
        {response && <span className={`state-pill state-${response.state.toLowerCase()}`}>{response.state}</span>}
      </div>

      <div className="quick-prompts">
        {QUICK_PROMPTS.map((prompt) => (
          <button key={prompt} className="quick" disabled={loading} onClick={() => onSend(prompt)}>{prompt}</button>
        ))}
      </div>

      <div className="message-list">
        {messages.map((message, index) => (
          <div key={index} className={`message ${message.role}`}>
            <div className="message-role">{message.role === 'user' ? '用户' : 'Agent'}</div>
            <div className="message-bubble">{message.content}</div>
            <div className="message-time">{message.time}</div>
          </div>
        ))}

        {order && !order.error && (
          <div className="info-card">
            <div className="info-title">订单信息</div>
            <div className="info-grid">
              <div><span>订单号</span><strong>{String(order.order_no)}</strong></div>
              <div><span>商品</span><strong>{String(order.item_name)}</strong></div>
              <div><span>金额</span><strong>¥{Number(order.amount).toFixed(2)}</strong></div>
              <div><span>状态</span><strong>{String(order.status)}</strong></div>
            </div>
          </div>
        )}

        {logistics && !logistics.error && (
          <div className="info-card">
            <div className="info-title">物流轨迹</div>
            <div className="timeline">
              {(logistics.timeline as Array<{ time: string; status: string; location: string }> || []).map((item, index) => (
                <div className="timeline-item" key={index}>
                  <span className="timeline-dot" />
                  <span className="timeline-time">{item.time}</span>
                  <span className="timeline-status">{item.status}</span>
                  <span className="timeline-location">{item.location}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {eligibility && (
          <div className={`eligibility ${eligibility.eligible ? 'ok' : 'bad'}`}>
            {eligibility.eligible
              ? `退款校验通过${eligibility.requires_human_review ? ' · 金额超限，需人工审核' : ''}`
              : `退款校验未通过：${(eligibility.reasons as string[]).join('；')}`}
          </div>
        )}

        {showProposal && response && (
          <RefundProposalCard proposal={response.proposal!} onConfirm={onConfirm} />
        )}

        {response && <ToolTrace items={response.tool_trace} />}
        <div ref={endRef} />
      </div>

      <div className="composer">
        <input
          value={input}
          placeholder="输入订单号或咨询内容，例如：订单 OD202412001 想退款"
          onChange={(event) => setInput(event.target.value)}
          onKeyDown={(event) => event.key === 'Enter' && submit()}
        />
        <button className="btn primary" disabled={loading} onClick={submit}>{loading ? '处理中…' : '发送'}</button>
      </div>
    </div>
  )
}
