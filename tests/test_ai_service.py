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


def test_parse_darija_audio_to_m6_row() -> None:
    from src.ai_service import parse_voice_or_text_to_m6_row
    from src.excel_service import build_seed_dataset

    dataset = build_seed_dataset()
    cfg = AISettings(
        provider="Gemini (Google AI Studio)",
        api_key="AIzaDummyKey",
        model="gemini-2.5-flash",
    )
    mock_response = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "text": (
                                '{"project": "JLR", "family": "MEGA 551", "equipment": "ROB 1", '
                                '"shift": "Evening", "issue": "Printer not printing ticket on ROB 1", '
                                '"intervention": "Changed ribbon and restarted PC", '
                                '"time_minutes": 15, "maintenance_resp": "N", '
                                '"transcript": "JLR Mega 551 ROB 1 printer not printing, changed ribbon, 15 min"}'
                            )
                        }
                    ]
                }
            }
        ]
    }

    with patch("src.ai_service._http_post_json", return_value=mock_response) as mock_post:
        parsed = parse_voice_or_text_to_m6_row(
            dataset=dataset,
            ai_settings=cfg,
            default_programmer="HICHAM LACHIRI",
            default_shift="Morning",
            date_code="WK50-2",
            audio_bytes=b"FAKE_OGG_AUDIO_BYTES",
            audio_mime="audio/ogg",
        )
        sent_payload = mock_post.call_args[0][1]
        parts = sent_payload["contents"][0]["parts"]
        assert parts[1]["inlineData"]["mimeType"] == "audio/ogg"
        assert parsed.row.project == "JLR"
        assert parsed.row.family == "MEGA 551"
        assert parsed.row.equipment == "ROB 1"
        assert parsed.row.shift == "Evning"
        assert parsed.row.time_minutes == 15
        assert parsed.row.timing == ""
        assert parsed.row.maintenance_resp == "N"


def test_telegram_helpers() -> None:
    from src.telegram_bot import parse_allowed_ids

    assert parse_allowed_ids("12345, 67890; 111") == [12345, 67890, 111]
    assert parse_allowed_ids("") == []
