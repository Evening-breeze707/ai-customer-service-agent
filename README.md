# AI 客服与售后 Agent

题目一实现：基于 FastAPI + LangGraph 的事务型 Agent，支持订单咨询、物流查询、退款条件判断、方案确认、人工审批与状态持久化。

## 启动后端

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

接口文档：http://127.0.0.1:8000/docs

## 启动前端

```bash
cd frontend
npm install
npm run dev
```

页面：http://127.0.0.1:5173

## 可选：接入真实模型

复制 `.env.example` 为 `.env`，填写：

```
LLM_API_KEY=你的密钥
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
```

不填也能运行，Agent 会自动降级到规则解析器，演示结果完全可复现。

## 演示订单

| 订单号 | 场景 |
|---|---|
| OD202412001 | 符合条件，小额自动通过 |
| OD202412002 | 符合条件，高额转人工审核 |
| OD202412003 | 超过 7 天，拒绝 |
| OD202412004 | 虚拟商品已激活，拒绝 |
| OD202412005 | 未签收，拒绝 |
| OD202412006 | 已有进行中退款单，拒绝 |
