"""Central configuration. All secrets come from env; file defaults are safe."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_PROVIDERS_YAML = """
providers:
  - name: ollama
    base_url: http://localhost:11434/v1
    model: llama3.1:8b
    key_env: null
    rpm: 0            # 0 = unlimited
    rpd: 0
    tpm: 0
    supports_json_schema: true
    supports_tools: true
    enabled: true
  - name: groq
    base_url: https://api.groq.com/openai/v1
    model: openai/gpt-oss-20b
    key_env: GROQ_API_KEY
    rpm: 25
    rpd: 900
    tpm: 7000
    supports_json_schema: true
    supports_tools: false
    enabled: true
  - name: gemini
    base_url: https://generativelanguage.googleapis.com/v1beta/openai/
    model: gemini-2.5-flash
    key_env: GEMINI_API_KEY
    rpm: 8
    rpd: 200
    tpm: 200000
    supports_json_schema: true
    supports_tools: true
    enabled: true
  - name: openrouter
    base_url: https://openrouter.ai/api/v1
    model: meta-llama/llama-3.3-70b-instruct:free
    key_env: OPENROUTER_API_KEY
    rpm: 15
    rpd: 200
    tpm: 0
    supports_json_schema: false
    supports_tools: false
    enabled: true
"""


class ProviderSpec(BaseModel):
    name: str
    base_url: str
    model: str
    key_env: str | None = None
    rpm: int = 0
    rpd: int = 0
    tpm: int = 0
    tpd: int = 0
    supports_json_schema: bool = False
    supports_tools: bool = False
    enabled: bool = True
    strong_model: str | None = None  # optional stronger model for synthesis


class ProvidersConfig(BaseModel):
    providers: list[ProviderSpec] = Field(default_factory=list)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SRE_AGENT_", env_file=".env", extra="ignore")

    data_dir: Path = Path("data")
    providers_file: Path | None = None
    allow_raw_llm: bool = False  # never send unredacted data unless True
    web_timeout_s: float = 15.0
    fetch_max_bytes: int = 2 * 1024 * 1024
    llm_step_budget: int = 12
    llm_token_budget: int = 200_000
    investigation_time_budget_s: float = 600.0
    slack_webhook: str | None = None
    searxng_url: str = "http://localhost:8888"
    brave_api_key: str | None = None
    tavily_api_key: str | None = None
    serper_api_key: str | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()


def load_providers(settings: Settings | None = None) -> ProvidersConfig:
    settings = settings or get_settings()
    path = settings.providers_file
    if path and path.exists():
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    else:
        raw = yaml.safe_load(DEFAULT_PROVIDERS_YAML)
    return ProvidersConfig.model_validate(raw)


def provider_api_key(spec: ProviderSpec) -> str | None:
    if not spec.key_env:
        return None
    return os.environ.get(spec.key_env) or None
