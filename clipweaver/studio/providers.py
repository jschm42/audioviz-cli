"""Which AI services are set up. Addresses are in config.json, keys only in the .env next to it."""

from __future__ import annotations

import json
import os
import re
import threading
import time
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

import anthropic
import openai
from dotenv import dotenv_values, set_key, unset_key
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from clipweaver.studio.models import CLAUDE, ClaudeModel, Model, OpenAiModel
from clipweaver.studio.projects import ProjectError, slugify, write_json

if TYPE_CHECKING:
    from pathlib import Path

ANTHROPIC, OPENROUTER = "anthropic", "openrouter"
OPENROUTER_URL = "https://openrouter.ai/api/v1"
CONFIG_KEY = "studio_ai"
CHECK_TIMEOUT = 15
CATALOG_SECONDS = 3600
# Assumed while OpenRouter names no fixed price, as for its automatic model choice.
UNKNOWN_PRICES = (5e-6, 25e-6)


class AccessError(RuntimeError):
    """Raised when the active AI service cannot be used as it is set up."""


class ProviderBody(BaseModel):
    """What can be changed about a service. OpenRouter only has a model."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    name: str = Field("", max_length=60)
    base_url: str = Field("", max_length=300)
    model: str = Field("", max_length=200)
    # Dollars per million tokens, as in the price lists.
    input_price: float = Field(0, ge=0, le=10_000)
    output_price: float = Field(0, ge=0, le=10_000)
    images: bool = True

    @field_validator("name", "base_url", "model")
    @classmethod
    def _trimmed(cls, value: str) -> str:
        return value.strip()

    @field_validator("base_url")
    @classmethod
    def _is_web_address(cls, value: str) -> str:
        if value:
            parts = urlsplit(value)
            if parts.scheme not in ("http", "https") or not parts.hostname:
                raise ValueError("Die Adresse muss mit http:// oder https:// beginnen.")
            # The address is stored in config.json and shown, so it must not carry a key.
            if "@" in parts.netloc or parts.query or parts.fragment:
                raise ValueError("Die Adresse darf keine Zugangsdaten und kein ? oder # enthalten.")
        return value.rstrip("/")


class Provider(ProviderBody):
    id: str = Field(pattern=r"^[a-z][a-z0-9_]*$", max_length=60)

    @property
    def env_name(self) -> str:
        return f"{self.id.upper()}_API_KEY"

    @property
    def fixed(self) -> bool:
        return self.id in (ANTHROPIC, OPENROUTER)


class Providers:
    def __init__(self, config_path: Path) -> None:
        self.config_path = config_path
        self.env_path = config_path.with_name(".env")
        self._lock = threading.RLock()
        self._catalog: tuple[float, list[dict[str, Any]]] = (0, [])

    # Setup

    def _read(self) -> dict[str, Any]:
        if not self.config_path.exists():
            return {}
        return json.loads(self.config_path.read_text(encoding="utf-8"))

    def _section(self) -> dict[str, Any]:
        section = self._read().get(CONFIG_KEY)
        return section if isinstance(section, dict) else {}

    def list(self) -> list[Provider]:
        section = self._section()
        openrouter_model = str(section.get("openrouter_model") or "")
        found = [
            Provider(id=ANTHROPIC, name="Claude", model=CLAUDE),
            Provider(
                id=OPENROUTER, name="OpenRouter", base_url=OPENROUTER_URL, model=openrouter_model
            ),
        ]
        try:
            found += [Provider.model_validate(item) for item in section.get("endpoints") or []]
        except ValidationError as exc:
            raise ProjectError(f"{self.config_path}: {CONFIG_KEY} ist ungültig: {exc}") from exc
        return found

    def get(self, provider_id: str) -> Provider:
        for provider in self.list():
            if provider.id == provider_id:
                return provider
        raise ProjectError(f"Anbieter nicht gefunden: {provider_id}")

    def active(self) -> Provider:
        wanted = self._section().get("active")
        providers = self.list()
        return next((p for p in providers if p.id == wanted), providers[0])

    def _change(self, **values: Any) -> None:
        data = self._read()
        data[CONFIG_KEY] = self._section() | values
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        write_json(self.config_path, data)

    def _save_endpoints(self, providers: list[Provider]) -> None:
        self._change(endpoints=[p.model_dump() for p in providers if not p.fixed])

    def activate(self, provider_id: str) -> None:
        with self._lock:
            self._change(active=self.get(provider_id).id)

    def add(self, body: ProviderBody) -> Provider:
        with self._lock:
            providers = self.list()
            base = slugify(body.name, "endpunkt").lower().replace("-", "_").lstrip("_0123456789")
            base = base or "endpunkt"
            taken = {provider.id for provider in providers}
            provider_id, number = base, 2
            while provider_id in taken:
                provider_id, number = f"{base}_{number}", number + 1
            provider = Provider(id=provider_id, **_complete(body))
            self._save_endpoints([*providers, provider])
            return provider

    def update(self, provider_id: str, body: ProviderBody) -> None:
        with self._lock:
            before = self.get(provider_id)
            if provider_id == ANTHROPIC:
                raise ProjectError("Das Modell von Claude ist fest eingestellt.")
            if provider_id == OPENROUTER:
                self._change(openrouter_model=body.model)
                return
            changed = Provider(id=provider_id, **_complete(body))
            if _server(changed) != _server(before):
                self.forget_key(provider_id)  # it was meant for the other server
            self._save_endpoints([changed if p.id == provider_id else p for p in self.list()])

    def remove(self, provider_id: str) -> None:
        with self._lock:
            provider = self.get(provider_id)
            if provider.fixed:
                raise ProjectError(f"{provider.name} lässt sich nicht entfernen.")
            self.forget_key(provider_id)
            self._save_endpoints([p for p in self.list() if p.id != provider_id])

    # Keys

    def _stored(self) -> dict[str, str | None]:
        # Read every time, so that changes made in an editor count at once.
        if not self.env_path.exists():
            return {}
        return dotenv_values(self.env_path, interpolate=False, encoding="utf-8")

    def key(self, provider: Provider) -> tuple[str, str]:
        """The key and where it comes from: "file", "environment" or "" if there is none."""
        if stored := self._stored().get(provider.env_name):
            return stored, "file"
        if value := os.environ.get(provider.env_name):
            return value, "environment"
        return "", ""

    def store_key(self, provider_id: str, key: str) -> None:
        key = key.strip()
        if not re.fullmatch(r"[\x21-\x7e]+", key):
            raise ProjectError("Der Schlüssel darf keine Leerzeichen oder Umlaute enthalten.")
        with self._lock:
            provider = self.get(provider_id)
            self.env_path.parent.mkdir(parents=True, exist_ok=True)
            self.env_path.touch(mode=0o600)
            set_key(self.env_path, provider.env_name, key, encoding="utf-8")

    def forget_key(self, provider_id: str) -> None:
        with self._lock:
            name = self.get(provider_id).env_name
            if name in self._stored():
                unset_key(self.env_path, name, encoding="utf-8")

    def overview(self) -> dict[str, Any]:
        """Everything the admin page shows. Never contains a key."""
        return {
            "envPath": str(self.env_path),
            "active": self.active().id,
            "providers": [
                {
                    **provider.model_dump(),
                    "fixed": provider.fixed,
                    "env_name": provider.env_name,
                    "key_source": self.key(provider)[1],
                }
                for provider in self.list()
            ],
        }

    # Use

    def claude(self) -> anthropic.Anthropic:
        """Uses the stored key, else the environment or `ant auth login`."""
        key, _ = self.key(self.get(ANTHROPIC))
        return anthropic.Anthropic(api_key=key) if key else anthropic.Anthropic()

    def _client(self, provider: Provider) -> openai.OpenAI:
        key, _ = self.key(provider)
        if not key and provider.id == OPENROUTER:
            raise AccessError("Für OpenRouter ist kein Schlüssel hinterlegt.")
        # The library insists on a key, but local servers such as Ollama need none.
        return openai.OpenAI(api_key=key or "none", base_url=provider.base_url)

    def check(self, provider: Provider) -> None:
        """Free request that shows whether address and key work."""
        try:
            if provider.id == ANTHROPIC:
                self.claude().with_options(timeout=CHECK_TIMEOUT).models.retrieve(CLAUDE)
                return
            client = self._client(provider).with_options(timeout=CHECK_TIMEOUT, max_retries=0)
            if provider.id == OPENROUTER:
                client.get("/key", cast_to=object)
            else:
                client.models.list()
        except openai.NotFoundError:
            pass  # the server answers, it just has no list of its models
        except TypeError as exc:  # raised by the Claude library when it finds no credentials
            raise AccessError("Es ist kein Zugang zur Claude API eingerichtet.") from exc
        except (anthropic.AuthenticationError, openai.AuthenticationError) as exc:
            raise AccessError(f"{provider.name} lehnt den Schlüssel ab.") from exc
        except (anthropic.APIError, openai.APIError) as exc:
            raise AccessError(f"{provider.name} antwortet nicht: {exc.message}") from exc
        if not provider.model:
            raise AccessError(f"Für {provider.name} ist noch kein Modell gewählt.")

    def _openrouter_models(self) -> list[dict[str, Any]]:
        fetched, models = self._catalog
        if time.monotonic() - fetched > CATALOG_SECONDS or not models:
            client = self._client(self.get(OPENROUTER)).with_options(timeout=CHECK_TIMEOUT)
            answer: Any = client.get("/models", cast_to=object)
            models = answer["data"]
            self._catalog = (time.monotonic(), models)
        return models

    def _openrouter_model(self, name: str) -> dict[str, Any]:
        try:
            models = self._openrouter_models()
        except openai.APIError as exc:
            raise AccessError(f"OpenRouter antwortet nicht: {exc.message}") from exc
        for model in models:
            if model["id"] == name:
                return model
        raise AccessError(f"Das Modell {name} gibt es bei OpenRouter nicht.")

    def models(self, provider_id: str) -> list[dict[str, Any]]:
        """The models to choose from, with prices per million tokens where they are known."""
        provider = self.get(provider_id)
        try:
            if provider.id == ANTHROPIC:
                return [{"id": CLAUDE}]
            if provider.id != OPENROUTER:
                client = self._client(provider).with_options(timeout=CHECK_TIMEOUT, max_retries=0)
                return sorted(({"id": m.id} for m in client.models.list()), key=lambda m: m["id"])
            found = []
            for model in self._openrouter_models():
                if "structured_outputs" in (model.get("supported_parameters") or []):
                    prices = [round(price * 1e6, 4) for price in _prices(model)]
                    found.append(
                        {
                            "id": model["id"],
                            "input_price": prices[0],
                            "output_price": prices[1],
                            "images": _sees_images(model),
                        }
                    )
            return sorted(found, key=lambda m: m["id"])
        except openai.APIError as exc:
            raise AccessError(f"{provider.name} liefert keine Modellliste: {exc.message}") from exc

    def sees_images(self, provider: Provider) -> bool:
        if provider.id == OPENROUTER:
            return _sees_images(self._openrouter_model(provider.model))
        return provider.images

    def model(self) -> Model:
        """The model that writes effects now."""
        provider = self.active()
        self.check(provider)
        if provider.id == ANTHROPIC:
            return ClaudeModel(self.claude())
        client = self._client(provider)
        if provider.id == OPENROUTER:
            prices = _prices(self._openrouter_model(provider.model))
            return OpenAiModel(client, provider.model, *prices, openrouter=True)
        return OpenAiModel(
            client, provider.model, provider.input_price / 1e6, provider.output_price / 1e6
        )


def _server(provider: Provider) -> tuple[str, str]:
    parts = urlsplit(provider.base_url)
    return parts.scheme, parts.netloc.lower()


def _complete(body: ProviderBody) -> dict[str, Any]:
    if not body.name or not body.base_url:
        raise ProjectError("Ein Endpunkt braucht einen Namen und eine Adresse.")
    return body.model_dump()


def _prices(model: dict[str, Any]) -> tuple[float, float]:
    """Dollars per token for input and output."""
    pricing = model.get("pricing") or {}
    prices = [float(pricing.get(name) or 0) for name in ("prompt", "completion")]
    # OpenRouter writes -1 when the price depends on the model it picks.
    return UNKNOWN_PRICES if min(prices) < 0 else (prices[0], prices[1])


def _sees_images(model: dict[str, Any]) -> bool:
    return "image" in ((model.get("architecture") or {}).get("input_modalities") or [])
