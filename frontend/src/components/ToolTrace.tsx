import type { ToolTraceItem } from '../types'

export default function ToolTrace({ items }: { items: ToolTraceItem[] }) {
  if (!items.length) return null

  return (
    <details className="trace">
      <summary>工具调用轨迹（{items.length}）</summary>
      <div className="trace-list">
        {items.map((item, index) => (
          <div className="trace-item" key={`${item.tool}-${index}`}>
            <div className="trace-head">
              <span className="trace-tool">{item.tool}</span>
              <span className="trace-latency">{item.latency_ms} ms</span>
            </div>
            <div className="trace-body">
              <div><span className="trace-label">入参</span><code>{JSON.stringify(item.args)}</code></div>
              <div><span className="trace-label">出参</span><code>{JSON.stringify(item.result)}</code></div>
            </div>
          </div>
        ))}
      </div>
    </details>
  )
}
