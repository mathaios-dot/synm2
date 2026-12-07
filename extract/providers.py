"""One interface, many LLM providers. config.toml [llm].provider picks one; nothing else changes.

Every provider gets the same system prompt and JSON schema (schema.py) and must return a dict.
Keys come only from environment variables (locally) or GitHub Secrets (in Actions).

  anthropic   ANTHROPIC_API_KEY   official SDK (pip install anthropic), structured outputs
  openai      OPENAI_API_KEY      OpenAI-compatible HTTP, json_schema response format
  deepseek    DEEPSEEK_API_KEY    OpenAI-compatible, json_object mode (schema in the prompt)
  mistral     MISTRAL_API_KEY     OpenAI-compatible, json_object mode
  openrouter  OPENROUTER_API_KEY  OpenAI-compatible, json_schema
  gemini      GEMINI_API_KEY      REST, responseSchema
  ollama / lmstudio / llamacpp    local OpenAI-compatible servers, no key, nothing leaves the machine
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass

# provider: (base url, env var for the key, default model, response-format style)
OPENAI_COMPATIBLE = {
    "openai": ("https://api.openai.com/v1", "OPENAI_API_KEY", "gpt-5-mini", "json_schema"),
    "deepseek": ("https://api.deepseek.com/v1", "DEEPSEEK_API_KEY", "deepseek-chat", "json_object"),
    "mistral": ("https://api.mistral.ai/v1", "MISTRAL_API_KEY", "mistral-small-latest", "json_object"),
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY", "deepseek/deepseek-chat", "json_schema"),
    "ollama": (os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434/v1"), "", "llama3.1", "json_object"),
    "lmstudio": (os.environ.get("LMSTUDIO_BASE_URL", "http://localhost:1234/v1"), "", "local-model", "json_schema"),
    "llamacpp": (os.environ.get("LLAMACPP_BASE_URL", "http://localhost:8080/v1"), "", "local-model", "json_object"),
}
ANTHROPIC_DEFAULT = "claude-opus-5-5"
GEMINI_DEFAULT = "gemini-2.5-flash"


class ProviderError(RuntimeError):
    pass


@dataclass
class Usage:
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0

    def add(self, i: int, o: int) -> None:
        self.calls += 1
        self.input_tokens += i or 0
        self.output_tokens += o or 0


class Provider:
    name = "base"

    def __init__(self, model: str = ""):
        self.model = model
        self.usage = Usage()

    def complete_json(self, system: str, user: str, schema: dict) -> dict:  # pragma: no cover - interface
        raise NotImplementedError


def _post(url: str, body: dict, headers: dict, timeout: int = 180) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise ProviderError(f"HTTP {e.code}: {e.read(500).decode('utf-8', 'replace')}") from e
    except urllib.error.URLError as e:
        raise ProviderError(f"cannot reach {url}: {e.reason}") from e


def _json_from_text(text: str) -> dict:
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1].rsplit("```", 1)[0]
    try:
        return json.loads(t)
    except json.JSONDecodeError as e:
        raise ProviderError(f"model did not return valid JSON: {e}") from e


class OpenAICompatible(Provider):
    def __init__(self, name: str, model: str = ""):
        base, env, default, mode = OPENAI_COMPATIBLE[name]
        super().__init__(model or default)
        self.name, self.base, self.mode = name, base.rstrip("/"), mode
        self.key = os.environ.get(env, "") if env else ""
        if env and not self.key:
            raise ProviderError(f"{env} is not set")

    def complete_json(self, system: str, user: str, schema: dict) -> dict:
        if self.mode == "json_schema":
            fmt = {"type": "json_schema", "json_schema": {"name": "opportunities", "strict": True, "schema": schema}}
        else:   # json_object: the schema travels in the prompt
            fmt = {"type": "json_object"}
            system = system + "\nReturn only a JSON object with this JSON Schema:\n" + json.dumps(schema)
        body = {"model": self.model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "response_format": fmt, "max_tokens": 8000}   # a listing page with many calls needs room
        headers = {"Authorization": f"Bearer {self.key}"} if self.key else {}
        if self.name == "openrouter":
            headers["X-Title"] = "SYNM opportunities pipeline"
        data = _post(f"{self.base}/chat/completions", body, headers)
        u = data.get("usage") or {}
        self.usage.add(u.get("prompt_tokens", 0), u.get("completion_tokens", 0))
        try:
            choice = data["choices"][0]
        except (KeyError, IndexError) as e:
            raise ProviderError(f"unexpected response: {str(data)[:300]}") from e
        if choice.get("finish_reason") == "length":
            raise ProviderError("output cut off at the token limit")
        return _json_from_text(choice["message"].get("content") or "")


class Anthropic(Provider):
    """Claude via the official SDK, with structured outputs (output_config.format)."""
    name = "anthropic"

    def __init__(self, model: str = ""):
        super().__init__(model or ANTHROPIC_DEFAULT)
        try:
            import anthropic
        except ImportError as e:
            raise ProviderError("pip install anthropic  (needed for provider = \"anthropic\")") from e
        self._anthropic = anthropic
        self.client = anthropic.Anthropic()   # reads ANTHROPIC_API_KEY (or an `ant auth login` profile)

    def complete_json(self, system: str, user: str, schema: dict) -> dict:
        a = self._anthropic
        try:
            resp = self.client.beta.messages.create(
                model=self.model,
                max_tokens=16000,
                system=system,
                messages=[{"role": "user", "content": user}],
                output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",   # if a safety classifier declines, the server retries on a fallback model
            )
        except a.RateLimitError as e:
            raise ProviderError(f"rate limited: {e}") from e
        except a.APIStatusError as e:
            raise ProviderError(f"HTTP {e.status_code}: {e.message}") from e
        except a.APIConnectionError as e:
            raise ProviderError(f"cannot reach the Claude API: {e}") from e
        self.usage.add(resp.usage.input_tokens, resp.usage.output_tokens)
        if resp.stop_reason == "refusal":
            raise ProviderError("the model declined this page")
        if resp.stop_reason == "max_tokens":
            raise ProviderError("output cut off at the token limit")
        text = next((b.text for b in resp.content if b.type == "text"), "")
        return _json_from_text(text)


class Gemini(Provider):
    name = "gemini"

    def __init__(self, model: str = ""):
        super().__init__(model or GEMINI_DEFAULT)
        self.key = os.environ.get("GEMINI_API_KEY", "")
        if not self.key:
            raise ProviderError("GEMINI_API_KEY is not set")

    @staticmethod
    def _gemini_schema(s: dict) -> dict:
        """Gemini's responseSchema is an OpenAPI subset: no additionalProperties, nullable instead of anyOf-null."""
        if "anyOf" in s:
            types = [x.get("type") for x in s["anyOf"]]
            base = next(x for x in s["anyOf"] if x.get("type") != "null")
            return {**Gemini._gemini_schema(base), "nullable": "null" in types}
        out = {k: v for k, v in s.items() if k not in ("additionalProperties",)}
        if "properties" in out:
            out["properties"] = {k: Gemini._gemini_schema(v) for k, v in out["properties"].items()}
        if "items" in out:
            out["items"] = Gemini._gemini_schema(out["items"])
        return out

    def complete_json(self, system: str, user: str, schema: dict) -> dict:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        body = {"systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": user}]}],
                "generationConfig": {"responseMimeType": "application/json", "responseSchema": self._gemini_schema(schema)}}
        data = _post(url, body, {"x-goog-api-key": self.key})
        u = data.get("usageMetadata") or {}
        self.usage.add(u.get("promptTokenCount", 0), u.get("candidatesTokenCount", 0))
        try:
            text = data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError) as e:
            raise ProviderError(f"unexpected response: {str(data)[:300]}") from e
        return _json_from_text(text)


def get_provider(name: str, model: str = "") -> Provider:
    name = name.lower().strip()
    if name == "anthropic":
        return Anthropic(model)
    if name == "gemini":
        return Gemini(model)
    if name in OPENAI_COMPATIBLE:
        return OpenAICompatible(name, model)
    raise ProviderError(f"unknown provider '{name}'. Choose: anthropic, gemini, {', '.join(OPENAI_COMPATIBLE)}")
