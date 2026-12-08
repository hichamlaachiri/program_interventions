"""AI rewrite service: converts Moroccan Darija / rough shopfloor notes into short, professional English."""

from __future__ import annotations

import base64
import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from src.generator import InterventionGenerator, _is_hardware_text
from src.models import InterventionRow, M6Dataset, format_wk_date


PROVIDER_CONFIGS: dict[str, dict[str, str]] = {
    "Gemini (Google AI Studio)": {
        "default_model": "gemini-2.5-flash",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/models",
        "needs_key": "yes",
    },
    "Groq (Fast Free Tier)": {
        "default_model": "llama-3.3-70b-versatile",
        "base_url": "https://api.groq.com/openai/v1/chat/completions",
        "needs_key": "yes",
    },
    "OpenAI": {
        "default_model": "gpt-4o-mini",
        "base_url": "https://api.openai.com/v1/chat/completions",
        "needs_key": "yes",
    },
    "Ollama (Local Offline)": {
        "default_model": "llama3.2",
        "base_url": "http://localhost:11434/api/chat",
        "needs_key": "no",
    },
}

DEFAULT_AI_PROVIDER = "Gemini (Google AI Studio)"

SYSTEM_PROMPT = (
    "You are helping a shopfloor programmer write short intervention logs in an Excel tracker (M6). "
    "The user writes a problem and/or fix in Moroccan Darija (Arabizi or Arabic script), French, or rough English.\n"
    "Rewrite them in simple, natural B1-level English — like a real technician/programmer wrote it quickly "
    "at work, NOT like an AI or formal report.\n"
    "Rules:\n"
    "1. Use simple everyday English words (e.g. 'changed', 'restarted', 'fixed', 'checked', 'added', 'not working', "
    "'not printing', 'missing'). NEVER use robotic/corporate AI words like 'remediated', 'facilitated', "
    "'subsequently', 'operational continuity', 'malfunction', 'diagnostics', 'validated output', or 'mitigated'.\n"
    "2. Keep it very short and direct:\n"
    "   - Issue: 3 to 10 words max.\n"
    "   - Intervention: 4 to 12 words max.\n"
    "3. Keep exact technical terms as-is: ROB, ALS, PFT, BCC, KIT, WinKHM, FocusLock, Focus, QCC, SCADA, "
    "C-Marking, Tork, Dackar LED, Press, Extrat BC, C://, Y:\\, .ini, etc.\n"
    "4. Style examples:\n"
    '   - Input: "printer mabghatch tprinti ticket f ROB 1 / bdlt ribbon u restartit pc"\n'
    '     Output: {"issue": "Printer not printing ticket on ROB 1", "intervention": "Changed ribbon and restarted PC"}\n'
    '   - Input: "focus app mabghach ykhdm / restartit focuslock u khdm"\n'
    '     Output: {"issue": "Focus app not working", "intervention": "Restarted FocusLock service"}\n'
    "5. If the user writes both the problem and fix in one box (leaving intervention blank), split it naturally "
    "into 'issue' and 'intervention'.\n"
    "6. Respond ONLY with a valid JSON object with exact keys: "
    '{"issue": "...", "intervention": "..."} — no markdown fences, no extra text.'
)


@dataclass
class AISettings:
    provider: str = DEFAULT_AI_PROVIDER
    api_key: str = ""
    model: str = "gemini-2.5-flash"
    custom_url: str = ""


@dataclass
class RewriteResult:
    issue: str
    intervention: str


def _extract_json_object(text: str) -> dict[str, Any]:
    """Parse JSON object from model output, tolerating markdown code fences."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if match:
        parsed = json.loads(match.group(0))
        if isinstance(parsed, dict):
            return parsed

    raise ValueError(f"AI returned unexpected format: {text[:200]}")


def _build_user_prompt(
    raw_issue: str,
    raw_intervention: str,
    context: dict[str, str] | None = None,
) -> str:
    ctx_parts = []
    if context:
        for key in ("project", "family", "equipment"):
            val = context.get(key, "").strip()
            if val:
                ctx_parts.append(f"{key.title()}: {val}")
    ctx_line = f"Context: {', '.join(ctx_parts)}\n" if ctx_parts else ""
    return (
        f"{ctx_line}"
        f"Raw Issue (Darija/notes): {raw_issue.strip() or '(not provided)'}\n"
        f"Raw Intervention / Root Cause (Darija/notes): {raw_intervention.strip() or '(not provided)'}\n"
        'Return JSON: {"issue": "...", "intervention": "..."}'
    )


def _http_post_json(url: str, payload: dict[str, Any], headers: dict[str, str], timeout: int = 30) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            return json.loads(body)
    except urllib.error.HTTPError as exc:
        err_body = ""
        try:
            err_body = exc.read().decode("utf-8", errors="replace")[:300]
        except Exception:  # noqa: BLE001
            pass
        raise RuntimeError(f"HTTP {exc.code} from AI provider: {err_body or exc.reason}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network error contacting AI provider: {exc.reason}") from exc


VERTEX_EXPRESS_BASE_URL = "https://aiplatform.googleapis.com/v1/publishers/google/models"


def _call_gemini(settings: AISettings, user_prompt: str) -> str:
    api_key = settings.api_key.strip()
    if not api_key:
        raise ValueError("Please set your Gemini API key in AI Settings.")
    model = settings.model.strip() or "gemini-2.5-flash"
    if settings.custom_url.strip():
        base = settings.custom_url.strip()
    elif api_key.startswith("AQ."):
        # Vertex AI Express Mode API keys use aiplatform.googleapis.com
        base = VERTEX_EXPRESS_BASE_URL
    else:
        base = PROVIDER_CONFIGS["Gemini (Google AI Studio)"]["base_url"]
    url = f"{base.rstrip('/')}/{model}:generateContent?key={api_key}"
    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json",
        },
    }
    resp = _http_post_json(url, payload, {"Content-Type": "application/json"})
    candidates = resp.get("candidates") or []
    if not candidates:
        raise RuntimeError(f"Empty response from Gemini: {resp}")
    parts = candidates[0].get("content", {}).get("parts") or []
    if not parts or "text" not in parts[0]:
        raise RuntimeError(f"Missing text in Gemini response: {resp}")
    return str(parts[0]["text"])


def _call_openai_compatible(settings: AISettings, user_prompt: str) -> str:
    cfg = PROVIDER_CONFIGS.get(settings.provider, PROVIDER_CONFIGS["OpenAI"])
    if cfg["needs_key"] == "yes" and not settings.api_key.strip():
        raise ValueError(f"Please set your API key for {settings.provider} in AI Settings.")
    url = settings.custom_url.strip() or cfg["base_url"]
    model = settings.model.strip() or cfg["default_model"]
    headers = {"Content-Type": "application/json"}
    if settings.api_key.strip():
        headers["Authorization"] = f"Bearer {settings.api_key.strip()}"
    payload = {
        "model": model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
    }
    resp = _http_post_json(url, payload, headers)
    choices = resp.get("choices") or []
    if not choices:
        raise RuntimeError(f"Empty response from {settings.provider}: {resp}")
    return str(choices[0]["message"]["content"])


def _call_ollama(settings: AISettings, user_prompt: str) -> str:
    url = settings.custom_url.strip() or PROVIDER_CONFIGS["Ollama (Local Offline)"]["base_url"]
    model = settings.model.strip() or "llama3.2"
    payload = {
        "model": model,
        "stream": False,
        "format": "json",
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
    }
    resp = _http_post_json(url, payload, {"Content-Type": "application/json"}, timeout=60)
    message = resp.get("message") or {}
    if "content" not in message:
        raise RuntimeError(f"Unexpected Ollama response: {resp}")
    return str(message["content"])


def rewrite_intervention_with_ai(
    raw_issue: str,
    raw_intervention: str,
    settings: AISettings,
    context: dict[str, str] | None = None,
) -> RewriteResult:
    """Rewrite Darija / rough shopfloor notes into short professional English."""
    if not raw_issue.strip() and not raw_intervention.strip():
        raise ValueError("Please write at least an Issue or Intervention note in Darija first.")

    user_prompt = _build_user_prompt(raw_issue, raw_intervention, context=context)

    if settings.provider == "Gemini (Google AI Studio)":
        raw_text = _call_gemini(settings, user_prompt)
    elif settings.provider == "Ollama (Local Offline)":
        raw_text = _call_ollama(settings, user_prompt)
    else:
        raw_text = _call_openai_compatible(settings, user_prompt)

    data = _extract_json_object(raw_text)
    issue = str(data.get("issue", "")).strip() or raw_issue.strip()
    intervention = str(data.get("intervention", "")).strip() or raw_intervention.strip()
    return RewriteResult(issue=issue, intervention=intervention)


VOICE_TO_ROW_SYSTEM_PROMPT = (
    "You are helping a shopfloor programmer log an intervention into an Excel tracker (M6) from a "
    "Moroccan Darija voice message (or text message).\n"
    "Listen carefully to the audio (or read the text) and extract ALL fields into ONE row.\n"
    "Rules:\n"
    "1. Match 'project', 'family', 'equipment', and 'shift' strictly to the exact spelling in the provided "
    "M6 Catalog whenever possible (e.g. keep 'Evning' if Evening shift, match 'MEGA 551', 'ROB 1', 'C-Marking', "
    "'Heavy Gauge Area', 'Press 02', etc.).\n"
    "2. Never mix a family or equipment from one project into another project.\n"
    "3. Write 'issue' (3-10 words) and 'intervention' (4-12 words) in simple, natural B1-level English — "
    "like a real technician wrote it quickly, NOT robotic AI corporate language.\n"
    "4. Keep exact technical acronyms: ROB, ALS, PFT, BCC, KIT, WinKHM, FocusLock, QCC, SCADA, "
    "C-Marking, Tork, Dackar LED, Press, C://, Y:\\, .ini, etc.\n"
    "5. 'time_minutes': integer minutes if mentioned in the audio (e.g. '15 d9i9a' -> 15, 'ns sa3a' -> 30, "
    "'sa3a' -> 60), otherwise null.\n"
    "6. 'maintenance_resp': 'Y' if maintenance team was involved / hardware repair mentioned, 'N' if not, "
    "or null if unclear.\n"
    "7. 'transcript': short 1-sentence summary of what was said.\n"
    "8. Respond ONLY with a valid JSON object with exact keys: "
    '{"project": "...", "family": "...", "equipment": "...", "shift": "...", '
    '"issue": "...", "intervention": "...", "time_minutes": 10, "maintenance_resp": "N", "transcript": "..."}'
)


@dataclass
class ParsedVoiceRow:
    row: InterventionRow
    transcript: str


def _call_gemini_parts(
    settings: AISettings,
    system_prompt: str,
    user_parts: list[dict[str, Any]],
    timeout: int = 45,
) -> str:
    api_key = settings.api_key.strip()
    if not api_key:
        raise ValueError("Please set your Gemini API key in AI Settings.")
    model = settings.model.strip() or "gemini-2.5-flash"
    if settings.custom_url.strip():
        base = settings.custom_url.strip()
    elif api_key.startswith("AQ."):
        base = VERTEX_EXPRESS_BASE_URL
    else:
        base = PROVIDER_CONFIGS["Gemini (Google AI Studio)"]["base_url"]
    url = f"{base.rstrip('/')}/{model}:generateContent?key={api_key}"
    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": user_parts}],
        "generationConfig": {
            "temperature": 0.15,
            "responseMimeType": "application/json",
        },
    }
    resp = _http_post_json(url, payload, {"Content-Type": "application/json"}, timeout=timeout)
    candidates = resp.get("candidates") or []
    if not candidates:
        raise RuntimeError(f"Empty response from Gemini: {resp}")
    parts = candidates[0].get("content", {}).get("parts") or []
    if not parts or "text" not in parts[0]:
        raise RuntimeError(f"Missing text in Gemini response: {resp}")
    return str(parts[0]["text"])


def _build_m6_catalog_text(dataset: M6Dataset) -> str:
    lines = ["M6 Catalog (use exact names from here):"]
    lines.append(f"- Shifts: {', '.join(dataset.shifts)}")
    for proj in dataset.projects:
        fams = dataset.families_by_project.get(proj, [])
        eqs = dataset.equipment_by_project.get(proj, [])
        lines.append(
            f"- Project '{proj}' -> Families: [{', '.join(fams[:30])}] | Equipment: [{', '.join(eqs[:30])}]"
        )
    return "\n".join(lines)


def _match_case_insensitive(value: str, candidates: list[str]) -> str:
    needle = value.strip().lower()
    if not needle:
        return ""
    for cand in candidates:
        if cand.strip().lower() == needle:
            return cand
    return ""


def parse_voice_or_text_to_m6_row(
    *,
    dataset: M6Dataset,
    ai_settings: AISettings,
    default_programmer: str = "HICHAM LACHIRI",
    default_shift: str = "Morning",
    date_code: str | None = None,
    audio_bytes: bytes | None = None,
    audio_mime: str = "audio/ogg",
    text_message: str = "",
) -> ParsedVoiceRow:
    """Convert a Darija voice note (audio_bytes) or text message into a validated M6 InterventionRow."""
    if not audio_bytes and not text_message.strip():
        raise ValueError("Either audio_bytes or text_message must be provided.")

    catalog_text = _build_m6_catalog_text(dataset)
    prompt_text = (
        f"{catalog_text}\n\n"
        f"Default shift if not mentioned: {default_shift}\n"
    )
    if text_message.strip():
        prompt_text += f"Message from programmer: {text_message.strip()}\n"
    else:
        prompt_text += "Extract the intervention details from the attached Darija audio.\n"

    if audio_bytes:
        if ai_settings.provider != "Gemini (Google AI Studio)":
            raise ValueError(
                "Audio voice recognition requires Gemini (Google AI Studio / Vertex Express) "
                "selected in AI Settings."
            )
        b64_audio = base64.b64encode(audio_bytes).decode("ascii")
        user_parts: list[dict[str, Any]] = [
            {"text": prompt_text},
            {"inlineData": {"mimeType": audio_mime, "data": b64_audio}},
        ]
        raw_text = _call_gemini_parts(ai_settings, VOICE_TO_ROW_SYSTEM_PROMPT, user_parts)
    else:
        if ai_settings.provider == "Gemini (Google AI Studio)":
            raw_text = _call_gemini_parts(
                ai_settings,
                VOICE_TO_ROW_SYSTEM_PROMPT,
                [{"text": prompt_text}],
            )
        elif ai_settings.provider == "Ollama (Local Offline)":
            raw_text = _call_ollama(ai_settings, f"{VOICE_TO_ROW_SYSTEM_PROMPT}\n\n{prompt_text}")
        else:
            raw_text = _call_openai_compatible(
                ai_settings, f"{VOICE_TO_ROW_SYSTEM_PROMPT}\n\n{prompt_text}"
            )

    data = _extract_json_object(raw_text)
    gen = InterventionGenerator(dataset)

    raw_proj = str(data.get("project") or "").strip()
    raw_fam = str(data.get("family") or "").strip()
    raw_eq = str(data.get("equipment") or "").strip()
    raw_shift = str(data.get("shift") or "").strip()

    matched_proj = _match_case_insensitive(raw_proj, dataset.projects) or raw_proj
    proj, fam, eq = gen._resolve_coherent_context(  # noqa: SLF001
        [matched_proj] if matched_proj else [],
        [raw_fam] if raw_fam else [],
        [raw_eq] if raw_eq else [],
    )

    # Normalize shift (map "evening" -> "Evning" if Evning is in dataset shifts)
    shift_lower = raw_shift.lower()
    if shift_lower in ("evening", "evning", "soir", "3chiya", "l3chiya"):
        shift = _match_case_insensitive("Evning", dataset.shifts) or "Evning"
    elif shift_lower in ("morning", "matin", "sba7", "sbah"):
        shift = _match_case_insensitive("Morning", dataset.shifts) or "Morning"
    elif shift_lower in ("admin", "normal"):
        shift = _match_case_insensitive("Admin", dataset.shifts) or "Admin"
    else:
        shift = _match_case_insensitive(raw_shift, dataset.shifts) or default_shift

    issue = str(data.get("issue") or "").strip() or "Shopfloor station issue"
    intervention = str(data.get("intervention") or "").strip() or "Checked and fixed issue"

    raw_time = data.get("time_minutes")
    time_minutes: int | None = None
    if raw_time is not None:
        try:
            parsed_t = int(round(float(raw_time)))
            if parsed_t >= 1:
                time_minutes = parsed_t
        except (TypeError, ValueError):
            time_minutes = None
    if time_minutes is None:
        time_minutes = gen.sample_time("medium")

    raw_maint = str(data.get("maintenance_resp") or "").strip().upper()
    if raw_maint in ("Y", "N"):
        maint = raw_maint
    else:
        maint = gen.sample_maintenance_resp(_is_hardware_text(issue, intervention, eq))

    transcript = str(data.get("transcript") or "").strip()

    row = InterventionRow(
        date_code=(date_code or format_wk_date()).strip(),
        programmer=default_programmer.strip() or "HICHAM LACHIRI",
        project=proj,
        family=fam,
        shift=shift,
        equipment=eq,
        issue_description=issue,
        intervention_description=intervention,
        time_minutes=time_minutes,
        timing="",  # Strictly blank
        maintenance_resp=maint,
        comment="",
        selected=True,
    )
    return ParsedVoiceRow(row=row, transcript=transcript)
