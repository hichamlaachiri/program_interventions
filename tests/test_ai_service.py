"""Unit tests for AI Darija -> short professional English rewrite service."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from src.ai_service import (
    AISettings,
    _extract_json_object,
    rewrite_intervention_with_ai,
)


def test_extract_json_object_handles_fences_and_plain() -> None:
    plain = '{"issue": "Printer ribbon error", "intervention": "Replaced thermal ribbon and tested"}'
    assert _extract_json_object(plain)["issue"] == "Printer ribbon error"

    fenced = '```json\n{"issue": "FocusLock issue", "intervention": "Restarted FocusLock service"}\n```'
    parsed = _extract_json_object(fenced)
    assert parsed["issue"] == "FocusLock issue"
    assert parsed["intervention"] == "Restarted FocusLock service"


def test_rewrite_empty_input_raises() -> None:
    cfg = AISettings(provider="Gemini (Google AI Studio)", api_key="dummy")
    with pytest.raises(ValueError):
        rewrite_intervention_with_ai("   ", "", cfg)


def test_rewrite_intervention_with_mocked_gemini() -> None:
    cfg = AISettings(provider="Gemini (Google AI Studio)", api_key="test-key", model="gemini-2.5-flash")
    mock_response = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "text": '{"issue": "Label printer not printing tickets on ROB 1", "intervention": "Replaced thermal ribbon and restarted print spooler"}'
                        }
                    ]
                }
            }
        ]
    }
    with patch("src.ai_service._http_post_json", return_value=mock_response) as mock_post:
        result = rewrite_intervention_with_ai(
            "printer mabghatch tprinti ticket f ROB 1",
            "bdlt ribbon u restartit spooler",
            cfg,
            context={"project": "JLR", "family": "MEGA 551", "equipment": "ROB 1"},
        )
        assert mock_post.called
        assert result.issue == "Label printer not printing tickets on ROB 1"
        assert result.intervention == "Replaced thermal ribbon and restarted print spooler"


def test_vertex_express_aq_key_routing() -> None:
    cfg = AISettings(
        provider="Gemini (Google AI Studio)",
        api_key="AQ.dummy-vertex-express-key",
        model="gemini-2.5-flash",
    )
    mock_response = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "text": '{"issue": "FocusLock issue on ROB", "intervention": "Restarted FocusLock service"}'
                        }
                    ]
                }
            }
        ]
    }
    with patch("src.ai_service._http_post_json", return_value=mock_response) as mock_post:
        result = rewrite_intervention_with_ai("focuslock wa9f", "restartito", cfg)
        called_url = mock_post.call_args[0][0]
        assert called_url.startswith("https://aiplatform.googleapis.com/v1/publishers/google/models/")
        assert result.issue == "FocusLock issue on ROB"
