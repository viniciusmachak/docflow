"""Fake LLM responses so tests never call OpenAI."""

import json

from openai.types.chat import ChatCompletionMessage, ChatCompletionMessageToolCall
from openai.types.chat.chat_completion_message_tool_call import Function

from app.schemas.extraction import DocumentClassification, InvoiceData

INVOICE = InvoiceData(
    supplier="Example Company",
    tax_id="12345678000199",
    customer=None,
    invoice_number="1024",
    issue_date="2026-12-01",
    due_date=None,
    currency="BRL",
    total_amount=1500.0,
    items=[],
)


def fake_parse_structured(db, user_id, operation, messages, response_format):
    if response_format is DocumentClassification:
        return DocumentClassification(document_type="invoice", confidence=0.98)
    return INVOICE


def tool_call(call_id: str, name: str, arguments: dict) -> ChatCompletionMessage:
    return ChatCompletionMessage(
        role="assistant",
        content=None,
        tool_calls=[
            ChatCompletionMessageToolCall(
                id=call_id,
                type="function",
                function=Function(name=name, arguments=json.dumps(arguments)),
            )
        ],
    )


def final_answer(text: str) -> ChatCompletionMessage:
    return ChatCompletionMessage(role="assistant", content=text)


def scripted_chat(responses: list[ChatCompletionMessage]):
    """Return a chat_with_tools replacement that replays responses in order."""
    queue = list(responses)

    def chat_with_tools(db, user_id, messages, tools):
        return queue.pop(0)

    return chat_with_tools
