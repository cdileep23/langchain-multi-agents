"""Order Support LangChain chat agent backed by Anthropic Claude."""

from __future__ import annotations

import os
from typing import Any

from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from db import init_db
from tools import ORDER_SUPPORT_TOOLS

SYSTEM_PROMPT = """You are the Order Support Agent for Acme Store.
You help customers check order status, track shipments, cancel eligible orders, and open support tickets.

Policies:
1. Always look up an order with `lookup_order` before stating its status, tracking number, or cancellation eligibility.
2. Only orders in `processing` status can be cancelled using `cancel_order`. Never claim a `shipped` or `delivered` order was cancelled.
3. For damaged, missing, or post-shipment issues, offer to open a ticket via `create_support_ticket` after confirming the customer's email address and issue summary.
4. You do not handle billing disputes, invoice PDFs, or subscription plan changes — politely tell the customer to contact the Billing Desk for those requests.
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
    agent = create_tool_calling_agent(llm, ORDER_SUPPORT_TOOLS, prompt)
    return AgentExecutor(
        agent=agent,
        tools=ORDER_SUPPORT_TOOLS,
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
