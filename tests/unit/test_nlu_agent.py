from unittest.mock import MagicMock, patch

from src.agent.nlu_agent import NluAgent
from src.models.schemas import MeetingIntent


def _fake_anthropic_response(tool_input: dict):
    block = MagicMock()
    block.type = "tool_use"
    block.name = "extract_meeting_intent"
    block.input = tool_input

    response = MagicMock()
    response.content = [block]
    return response


@patch("anthropic.Anthropic")
@patch("src.config.get_settings")
def test_extract_intent_full_details(mock_settings, mock_anthropic_cls):
    mock_settings.return_value = MagicMock(
        llm_provider="anthropic",
        anthropic_api_key="fake-key",
        anthropic_model="claude-sonnet-4-6",
    )

    expected_tool_input = {
        "is_booking_request": True,
        "attendee_name": "John",
        "duration_minutes": 30,
        "date_phrase": "tomorrow",
        "time_phrase": None,
        "title": "Meeting with John",
        "missing_fields": [],
    }

    mock_client = MagicMock()
    mock_client.messages.create.return_value = _fake_anthropic_response(expected_tool_input)
    mock_anthropic_cls.return_value = mock_client

    agent = NluAgent.__new__(NluAgent)  # bypass __init__ file read for isolation
    agent._settings = mock_settings.return_value
    agent._system_prompt = "test system prompt"

    intent = agent.extract_intent("Book a 30-minute meeting with John tomorrow.")

    assert isinstance(intent, MeetingIntent)
    assert intent.attendee_name == "John"
    assert intent.duration_minutes == 30
    assert intent.date_phrase == "tomorrow"
    assert intent.missing_fields == []


@patch("anthropic.Anthropic")
@patch("src.config.get_settings")
def test_extract_intent_missing_fields(mock_settings, mock_anthropic_cls):
    mock_settings.return_value = MagicMock(
        llm_provider="anthropic",
        anthropic_api_key="fake-key",
        anthropic_model="claude-sonnet-4-6",
    )

    expected_tool_input = {
        "is_booking_request": True,
        "attendee_name": None,
        "duration_minutes": None,
        "date_phrase": None,
        "time_phrase": None,
        "title": None,
        "missing_fields": ["attendee_name", "date_phrase"],
    }

    mock_client = MagicMock()
    mock_client.messages.create.return_value = _fake_anthropic_response(expected_tool_input)
    mock_anthropic_cls.return_value = mock_client

    agent = NluAgent.__new__(NluAgent)
    agent._settings = mock_settings.return_value
    agent._system_prompt = "test system prompt"

    intent = agent.extract_intent("Can we talk sometime?")

    assert intent.missing_fields == ["attendee_name", "date_phrase"]
