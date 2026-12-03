import type { ChatResponse, RefundRecord } from './types'

const BASE = '/api'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  })
  if (!response.ok) {
    const text = await response.text()
    throw new Error(text || `请求失败：${response.status}`)
  }
  return response.json() as Promise<T>
}

export function postChat(sessionId: string, message: string) {
  return request<ChatResponse>('/chat', {
    method: 'POST',
    body: JSON.stringify({ session_id: sessionId, message }),
  })
}

export function confirmRefund(
  sessionId: string,
  proposalId: string,
  idempotencyKey: string,
  confirmed: boolean,
) {
  return request<ChatResponse>('/refunds/confirm', {
    method: 'POST',
    body: JSON.stringify({
      session_id: sessionId,
      proposal_id: proposalId,
      idempotency_key: idempotencyKey,
      confirmed,
    }),
  })
}

export function getAdminRefunds(status?: string) {
  return request<RefundRecord[]>(`/admin/refunds${status ? `?status=${status}` : ''}`)
}

export function reviewRefund(refundId: string, approve: boolean) {
  return request<RefundRecord>(`/admin/refunds/${refundId}/review?approve=${approve}`, {
    method: 'POST',
  })
}
