"""
Uses an LLM's structured tool-calling capability to convert a free-text
request ("Book a 30-minute meeting with John tomorrow") into a
`MeetingIntent` object.

Design decisions:
- The LLM is used ONLY for language understanding (extracting entities),
  never for date arithmetic or for deciding whether a calendar slot is
  free — that logic lives in deterministic code (date_parser.py,
  calendar_service.py). This bounds the "AI agency" of the system and
  avoids hallucinated dates/times reaching the calendar.
- A single tool (`extract_meeting_intent`) is exposed with a strict JSON
  schema; the model must call it, so the response is always structured.
- Supports Anthropic (default) and OpenAI as interchangeable providers.
"""

import json

from src.config import get_settings
from src.models.schemas import MeetingIntent
from src.utils.logger import get_logger

logger = get_logger(__name__)

SYSTEM_PROMPT_PATH = "prompts/system_prompt.txt"

EXTRACTION_TOOL_SCHEMA = {
    "name": "extract_meeting_intent",
    "description": "Extract structured meeting-booking details from the user's message.",
    "input_schema": {
        "type": "object",
        "properties": {
            "is_booking_request": {
                "type": "boolean",
                "description": "True if the user is asking to schedule/book a meeting.",
            },
            "attendee_name": {
                "type": ["string", "null"],
                "description": "Name of the person to meet with, e.g. 'John'.",
            },
            "duration_minutes": {
                "type": ["integer", "null"],
                "description": "Requested meeting duration in minutes. Null if not stated.",
            },
            "date_phrase": {
                "type": ["string", "null"],
                "description": "The RAW date phrase exactly as the user said it, e.g. 'tomorrow', 'next Monday'. Do not resolve it to a real date yourself.",
            },
            "time_phrase": {
                "type": ["string", "null"],
                "description": "The RAW time phrase exactly as the user said it, e.g. '2pm', 'morning'. Null if unspecified.",
            },
            "title": {
                "type": ["string", "null"],
                "description": "A short meeting title, inferred if not explicit, e.g. 'Meeting with John'.",
            },
            "missing_fields": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of required fields the user did not provide (e.g. ['attendee_name']).",
            },
        },
        "required": ["is_booking_request", "missing_fields"],
    },
}


class NluAgentError(Exception):
    pass


class NluAgent:
    def __init__(self):
        self._settings = get_settings()
        with open(SYSTEM_PROMPT_PATH, "r", encoding="utf-8") as f:
            self._system_prompt = f.read()

    def extract_intent(self, message: str) -> MeetingIntent:
        provider = self._settings.llm_provider.lower()
        if provider == "anthropic":
            raw = self._extract_with_anthropic(message)
        elif provider == "openai":
            raw = self._extract_with_openai(message)
        else:
            raise NluAgentError(f"Unsupported LLM provider: {provider}")

        return MeetingIntent(**raw)

    # -- Provider implementations -------------------------------------------------

    def _extract_with_anthropic(self, message: str) -> dict:
        import anthropic

        if not self._settings.anthropic_api_key:
            raise NluAgentError("ANTHROPIC_API_KEY is not configured.")

        client = anthropic.Anthropic(api_key=self._settings.anthropic_api_key)
        response = client.messages.create(
            model=self._settings.anthropic_model,
            max_tokens=500,
            system=self._system_prompt,
            tools=[EXTRACTION_TOOL_SCHEMA],
            tool_choice={"type": "tool", "name": "extract_meeting_intent"},
            messages=[{"role": "user", "content": message}],
        )

        for block in response.content:
            if block.type == "tool_use" and block.name == "extract_meeting_intent":
                return block.input

        raise NluAgentError("Model did not return a tool_use block as expected.")

    def _extract_with_openai(self, message: str) -> dict:
        from openai import OpenAI

        if not self._settings.openai_api_key:
            raise NluAgentError("OPENAI_API_KEY is not configured.")

        client = OpenAI(api_key=self._settings.openai_api_key)
        tool = {
            "type": "function",
            "function": {
                "name": EXTRACTION_TOOL_SCHEMA["name"],
                "description": EXTRACTION_TOOL_SCHEMA["description"],
                "parameters": EXTRACTION_TOOL_SCHEMA["input_schema"],
            },
        }
        response = client.chat.completions.create(
            model=self._settings.openai_model,
            messages=[
                {"role": "system", "content": self._system_prompt},
                {"role": "user", "content": message},
            ],
            tools=[tool],
            tool_choice={"type": "function", "function": {"name": "extract_meeting_intent"}},
        )

        message_out = response.choices[0].message
        if not message_out.tool_calls:
            raise NluAgentError("Model did not return a tool call as expected.")

        args = message_out.tool_calls[0].function.arguments
        return json.loads(args)
