export type ToolTraceItem = {
  tool: string
  args: Record<string, unknown>
  result: Record<string, unknown>
  latency_ms: number
}

export type Proposal = {
  id: string
  order_no: string
  amount: number
  reason: string
  method: string
  eta: string
  created_at: string
}

export type ChatResponse = {
  session_id: string
  reply: string
  state: string
  intent: string
  actions: Array<{ type: string; [key: string]: unknown }>
  tool_trace: ToolTraceItem[]
  proposal: Proposal | null
  context: {
    order?: Record<string, any>
    logistics?: Record<string, any>
    eligibility?: Record<string, any>
    refund?: Record<string, any>
  }
}

export type ChatMessage = {
  role: 'user' | 'assistant'
  content: string
  time: string
}

export type RefundRecord = {
  id: string
  order_no: string
  amount: number
  reason: string
  status: string
  idempotency_key: string
  created_at: string
  reviewed_at?: string | null
  reviewer?: string | null
}
