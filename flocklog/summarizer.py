"""Optional trend summary through an OpenAI-compatible chat endpoint.

Defaults to a local Ollama server. No key is required for the default and no
credential is ever written to the log file.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from .analysis import compute_stats

DEFAULT_URL = "http://localhost:11434/v1"
DEFAULT_MODEL = "llama3.2"
DEFAULT_TIMEOUT = 60


class SummarizerError(Exception):
    """Raised when the optional model endpoint cannot produce a summary."""


def _endpoint(url: str) -> str:
    cleaned = url.rstrip("/")
    if cleaned.endswith("/chat/completions"):
        return cleaned
    return cleaned + "/chat/completions"


def build_prompt(stats: dict) -> str:
    decline = stats["decline"]
    lines = [
        f"Flock window: {stats['window_start']} to {stats['as_of']} "
        f"({stats['days_recorded']} recorded days).",
        f"Active hens: {stats['active_hens']}.",
        f"Eggs: {stats['total_eggs']} total"
        + (
            f", {stats['eggs_per_recorded_day']} per recorded day."
            if stats["eggs_per_recorded_day"] is not None
            else "."
        ),
        f"Feed used: {stats['total_feed_kg']} kg.",
    ]
    if stats["feed_cost_per_kg"] is not None:
        lines.append(f"Feed price: ${stats['feed_cost_per_kg']:.2f} per kg.")
    if stats["feed_cost_per_egg"] is not None:
        lines.append(f"Feed cost per egg: ${stats['feed_cost_per_egg']:.2f}.")
    else:
        lines.append("Feed cost per egg: unavailable (missing feed purchase data).")
    lines.append(
        f"Molt days: {stats['molt_days']}; predator event days: {stats['predator_days']}."
    )
    if stats["hens"]:
        hen_bits = []
        for hen in stats["hens"]:
            hen_bits.append(
                f"{hen['name']} ({hen['age_days']} days old, {hen['status']})"
            )
        lines.append("Hens: " + "; ".join(hen_bits) + ".")
    lines.append("Trend signal: " + decline["reason"])
    return "\n".join(lines)


def summarize(
    data: dict,
    window: int = 30,
    url: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
    timeout: int = DEFAULT_TIMEOUT,
) -> str:
    stats = compute_stats(data, window=window)
    prompt = build_prompt(stats)
    endpoint = _endpoint(url or os.environ.get("FLOCKLOG_LLM_URL") or DEFAULT_URL)
    model_name = model or os.environ.get("FLOCKLOG_LLM_MODEL") or DEFAULT_MODEL
    key = api_key or os.environ.get("FLOCKLOG_LLM_API_KEY")

    payload = {
        "model": model_name,
        "temperature": 0.2,
        "stream": False,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a careful record-keeping assistant for a backyard "
                    "chicken keeper. Summarize the supplied log in plain English "
                    "like a knowledgeable friend. Point out production and feed-cost "
                    "trends, possible molt, age, or predator signals, and simple "
                    "record-keeping next steps. This is educational only: never "
                    "diagnose illness or give medical or veterinary advice. Do not "
                    "invent data that is not in the log."
                ),
            },
            {"role": "user", "content": prompt},
        ],
    }
    body = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"

    request = urllib.request.Request(endpoint, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        raise SummarizerError(f"Model endpoint returned HTTP {exc.code}: {detail}")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise SummarizerError(
            f"Could not reach the model endpoint at {endpoint}: {exc}. "
            "Start Ollama or pass --url for another OpenAI-compatible server."
        )

    try:
        parsed = json.loads(raw)
        content = parsed["choices"][0]["message"]["content"]
    except (json.JSONDecodeError, KeyError, IndexError, TypeError):
        raise SummarizerError(
            "The model response was not in the expected OpenAI chat format."
        )
    if not isinstance(content, str) or not content.strip():
        raise SummarizerError("The model returned an empty summary.")
    return content.strip()
