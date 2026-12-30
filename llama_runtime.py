"""UI-independent llama.cpp client and evaluation helpers."""
from __future__ import annotations

from pathlib import Path
import math
from typing import Any
import requests

from runtime_settings import validate_local_llama_url


def select_loaded_model_id(models: Any, configured_model: str = "",
                           fallback_hint: str = "") -> str:
    """Choose only an ID actually advertised by the loaded llama.cpp server."""
    if not isinstance(models, list):
        raise RuntimeError("llama.cpp returned an invalid model list.")
    available = [
        item.strip() for item in models
        if isinstance(item, str) and item.strip()
    ]
    configured = str(configured_model or "").strip()
    if configured:
        if configured in available:
            return configured
        raise RuntimeError(
            f"Configured llama.cpp model ID is not loaded: {configured!r}. "
            f"Loaded model IDs: {', '.join(available[:5]) or 'none'}."
        )
    hint = str(fallback_hint or "").strip()
    if hint and hint in available:
        return hint
    if available:
        return available[0]
    raise RuntimeError("No llama.cpp model is loaded.")


def llama_response_text(payload: Any) -> str:
    """Extract assistant text from llama.cpp's OpenAI-compatible response envelope."""
    if not isinstance(payload, dict):
        raise ValueError("Response must be a JSON object.")
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        raise ValueError("Response is missing choices[0].")
    message = choices[0].get("message")
    if not isinstance(message, dict) or not isinstance(message.get("content"), str):
        raise ValueError("Response is missing textual choices[0].message.content.")
    content = message["content"].strip()
    if not content:
        raise ValueError("Model returned no user-facing assistant text. Check its reasoning settings and token limit.")
    return content


def build_model_evaluation_command(script_path: str, python_executable: str,
                                       base_url: str, output_path: str,
                                       options: dict[str, Any]) -> list[str]:
    """Build a safe CLI invocation, constrained to a local llama.cpp endpoint."""
    base_url = validate_local_llama_url(str(base_url or "").strip())
    script = Path(script_path).expanduser().resolve()
    if not script.is_file():
        raise FileNotFoundError(f"Evaluation runner not found: {script}")
    output = Path(output_path).expanduser().resolve()
    return [
        str(python_executable), "-u", str(script), "--url", base_url,
        "--output", str(output),
        "--temperature", str(options.get("temperature", 0.75)),
        "--top-p", str(options.get("top_p", 0.9)),
        "--top-k", str(options.get("top_k", 40)),
        "--repeat-penalty", str(options.get("repeat_penalty", 1.1)),
        "--max-tokens", str(options.get("num_predict", 180)),
    ]


def llama_smoke_test(base_url: str, model: str, options: dict[str, Any],
                       timeout: float = 30) -> str:
    """Generate one harmless local completion to verify model inference end-to-end."""
    payload = [{"role": "user", "content": "For a connection check, reply with a short greeting."}]
    response = llama_chat_completion(base_url, model, payload, options, timeout)
    return llama_response_text(response)


def llama_chat_completion(base_url: str, model: str, messages: list[dict[str, str]],
                          options: dict[str, Any], timeout: float,
                          allowed_hosts: set[str] | None = None) -> dict[str, Any]:
    """Call llama.cpp through loopback or an explicitly trusted internal service host."""
    if (isinstance(timeout, bool) or not isinstance(timeout, (int, float))
            or not math.isfinite(timeout) or not 1 <= timeout <= 600):
        raise ValueError("llama.cpp request timeout must be a finite number between 1 and 600 seconds.")
    base_url = validate_local_llama_url(base_url, allowed_hosts=allowed_hosts)
    payload = {
        "model": model, "messages": messages, "stream": False,
        "temperature": options.get("temperature", 0.75),
        "top_p": options.get("top_p", 0.9),
        "top_k": options.get("top_k", 40),
        "repeat_penalty": options.get("repeat_penalty", 1.1),
        "max_tokens": options.get("num_predict", 180),
        # Keep reasoning disabled for the user-facing Number 5 reply. The pinned
        # Qwen3.5 GGUF explicitly documents enable_thinking=false for llama.cpp.
        "reasoning_effort": "none",
        "chat_template_kwargs": {"enable_thinking": False},
    }
    endpoint = base_url.rstrip("/") + "/chat/completions"
    response = requests.post(endpoint, json=payload, timeout=timeout)
    # llama.cpp builds differ in their support for OpenAI-compatible reasoning
    # extensions. A 400 is a rejected request (not a completed generation), so
    # retry once using the portable chat-completions fields before surfacing the
    # server's actual validation error to the runtime.
    if response.status_code == 400 and ("reasoning_effort" in payload or "chat_template_kwargs" in payload):
        # The rejected response body is not consumed before retrying. Release its
        # connection explicitly so repeated compatibility fallbacks cannot leak
        # pooled HTTP connections under sustained chat traffic.
        response.close()
        compatible_payload = dict(payload)
        compatible_payload.pop("reasoning_effort", None)
        compatible_payload.pop("chat_template_kwargs", None)
        response = requests.post(endpoint, json=compatible_payload, timeout=timeout)
    try:
        response.raise_for_status()
        return response.json()
    finally:
        # Always release the final response, including HTTP and JSON decode
        # failures. Successful json() calls normally consume the body, but
        # explicit closure also covers error paths and mocked/custom responses.
        response.close()
