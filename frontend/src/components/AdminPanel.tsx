import { useCallback, useEffect, useState } from 'react'
import { getAdminRefunds, reviewRefund } from '../api'
import type { RefundRecord } from '../types'

export default function AdminPanel() {
  const [refunds, setRefunds] = useState<RefundRecord[]>([])
  const [loading, setLoading] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      setRefunds(await getAdminRefunds())
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { void load() }, [load])

  const review = async (refund: RefundRecord, approve: boolean) => {
    await reviewRefund(refund.id, approve)
    await load()
  }

  return (
    <div className="admin-panel">
      <div className="admin-header">
        <div>
          <div className="chat-title">客服审核台</div>
          <div className="chat-subtitle">查看全部退款单，处理超过自动阈值的申请</div>
        </div>
        <button className="btn ghost" onClick={() => void load()} disabled={loading}>刷新</button>
      </div>

      {refunds.length === 0 && <div className="empty">暂无退款单</div>}

      <div className="refund-table">
        {refunds.map((refund) => (
          <div className="refund-row" key={refund.id}>
            <div className="refund-main">
              <strong>{refund.id}</strong>
              <span>{refund.order_no}</span>
              <span>¥{refund.amount.toFixed(2)}</span>
              <span className={`refund-status ${refund.status.toLowerCase()}`}>{refund.status}</span>
            </div>
            <div className="refund-meta">{refund.reason} · {refund.created_at}</div>
            {refund.status === 'PENDING_REVIEW' && (
              <div className="refund-actions">
                <button className="btn primary small" onClick={() => void review(refund, true)}>通过</button>
                <button className="btn ghost small" onClick={() => void review(refund, false)}>拒绝</button>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}
