import type { Proposal } from '../types'

type Props = {
  proposal: Proposal
  disabled?: boolean
  onConfirm: (confirmed: boolean) => void
}

export default function RefundProposalCard({ proposal, disabled, onConfirm }: Props) {
  return (
    <div className="proposal-card">
      <div className="proposal-title">退款方案确认</div>
      <div className="proposal-grid">
        <div><span>退款单号</span><strong>{proposal.id}</strong></div>
        <div><span>订单号</span><strong>{proposal.order_no}</strong></div>
        <div><span>退款金额</span><strong className="amount">¥{proposal.amount.toFixed(2)}</strong></div>
        <div><span>退款方式</span><strong>{proposal.method}</strong></div>
        <div><span>到账时间</span><strong>{proposal.eta}</strong></div>
        <div><span>退款原因</span><strong>{proposal.reason}</strong></div>
      </div>
      <div className="proposal-actions">
        <button className="btn primary" disabled={disabled} onClick={() => onConfirm(true)}>确认退款</button>
        <button className="btn ghost" disabled={disabled} onClick={() => onConfirm(false)}>取消申请</button>
      </div>
      <div className="proposal-note">确认后才会写入退款单；重复点击不会生成第二笔。</div>
    </div>
  )
}
