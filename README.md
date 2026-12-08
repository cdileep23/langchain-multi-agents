# LangChain Multi-Agent Chat Repository

A monorepo containing two independent LangChain + Anthropic (`ChatAnthropic`) chat agents in separate subfolders:

- `agents/order-support/` — Order tracking, cancellations, and support tickets (FastAPI + LangChain `AgentExecutor` + SQLite).
- `agents/billing-desk/` — Invoice lookups, refund requests, and subscription plan changes (FastAPI + LangChain `AgentExecutor` + SQLite).

## Running an agent locally

### Order Support Agent
```bash
cd agents/order-support
pip install -r requirements.txt
export ANTHROPIC_API_KEY=your-key
uvicorn server:app --host 0.0.0.0 --port 8080
```

### Billing Desk Agent
```bash
cd agents/billing-desk
pip install -r requirements.txt
export ANTHROPIC_API_KEY=your-key
uvicorn server:app --host 0.0.0.0 --port 8081
```
