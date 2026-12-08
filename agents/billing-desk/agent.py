"""Billing Desk LangChain chat agent backed by Anthropic Claude."""

from __future__ import annotations

import os
from typing import Any

from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from db import init_db
from tools import BILLING_DESK_TOOLS

SYSTEM_PROMPT = """You are the Billing Desk Agent for Acme Cloud.
You help customers inspect invoices, submit refund requests, and switch subscription plans.

Policies:
1. Always inspect an invoice via `get_invoice` before quoting its amount, status, or refund eligibility.
2. Only `paid` invoices can be refunded with `request_refund`. Paid invoices up to $50 are automatically approved; amounts over $50 are queued for manual review.
3. Supported subscription plans for `update_subscription_plan` are `starter` ($19/month), `pro` ($49/month), and `team` ($99/month). Always confirm the new monthly price when updating a plan.
4. You do not handle physical shipments, order tracking, or order cancellations — politely direct those requests to Order Support.
5. Keep replies concise, accurate, and grounded strictly in tool results.
"""


def build_agent_executor() -> AgentExecutor:
    init_db()
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY environment variable is required")

    model_name = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")
    llm = ChatAnthropic(
        model=model_name,
        api_key=api_key,
        temperature=0,
        max_tokens=1024,
    )
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", SYSTEM_PROMPT),
            MessagesPlaceholder(variable_name="chat_history"),
            ("human", "{input}"),
            MessagesPlaceholder(variable_name="agent_scratchpad"),
        ]
    )
    agent = create_tool_calling_agent(llm, BILLING_DESK_TOOLS, prompt)
    return AgentExecutor(
        agent=agent,
        tools=BILLING_DESK_TOOLS,
        verbose=False,
        max_iterations=6,
    )


def run_turn(
    executor: AgentExecutor,
    message: str,
    chat_history: list[BaseMessage],
) -> tuple[str, list[BaseMessage]]:
    result: dict[str, Any] = executor.invoke(
        {"input": message, "chat_history": chat_history}
    )
    output = result.get("output", "")
    if isinstance(output, list):
        parts = [
            block.get("text", "") if isinstance(block, dict) else str(block)
            for block in output
        ]
        reply = "\n".join(p for p in parts if p).strip()
    else:
        reply = str(output).strip()
    updated_history = [
        *chat_history,
        HumanMessage(content=message),
        AIMessage(content=reply),
    ]
    return reply, updated_history
