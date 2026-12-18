import json
import os
from unittest.mock import Mock

import pytest

from prompt_based.infrastructure.ollama_client import (
    OllamaClient,
    OllamaClientConfig,
    OllamaOptions,
)


def make_client():
    return OllamaClient(
        OllamaClientConfig(
            url="http://ollama:11434",
            model="llama3.1:8b",
            options=OllamaOptions(seed=42),
            timeout_seconds=30,
        )
    )


def test_client_sends_unconstrained_prompt_and_returns_raw_response(monkeypatch):
    raw = {"response": "invalid RDF from model", "eval_count": 15}
    response = Mock()
    response.json.return_value = raw
    post = Mock(return_value=response)
    monkeypatch.setattr("prompt_based.infrastructure.ollama_client.requests.post", post)

    assert make_client().generate(system_prompt="System", prompt="Text") is raw
    response.raise_for_status.assert_called_once()
    assert "format" not in post.call_args.kwargs["json"]
    post.assert_called_once_with(
        "http://ollama:11434/api/generate",
        json={
            "model": "llama3.1:8b",
            "system": "System",
            "prompt": "Text",
            "stream": False,
            "options": {"seed": 42},
        },
        timeout=30,
    )


@pytest.mark.parametrize("payload", [[], None, {}, {"response": 42}])
def test_client_rejects_invalid_api_envelopes(monkeypatch, payload):
    response = Mock()
    response.json.return_value = payload
    monkeypatch.setattr(
        "prompt_based.infrastructure.ollama_client.requests.post", Mock(return_value=response)
    )
    with pytest.raises(RuntimeError, match="string response field"):
        make_client().generate(system_prompt="System", prompt="Text")


def test_env_config_forwards_only_supported_llm_settings(monkeypatch):
    settings = {
        "OLLAMA_SEED": "0",
        "OLLAMA_TEMPERATURE": "0",
        "OLLAMA_TOP_K": "40",
        "OLLAMA_TOP_P": "0.9",
        "OLLAMA_MIN_P": "0.05",
        "OLLAMA_NUM_PREDICT": "1536",
        "OLLAMA_TIMEOUT_SECONDS": "123.5",
        "OLLAMA_STOP": "ignored",
        "OLLAMA_NUM_CTX": "8192",
    }
    for name, value in settings.items():
        monkeypatch.setenv(name, value)
    response = Mock()
    response.json.return_value = {"response": '{"rdf": "example"}'}
    post = Mock(return_value=response)
    monkeypatch.setattr("prompt_based.infrastructure.ollama_client.requests.post", post)

    client = OllamaClient(OllamaClientConfig.from_env())
    client.generate(system_prompt="System", prompt="Text")

    assert post.call_args.kwargs["timeout"] == 123.5
    assert post.call_args.kwargs["json"]["options"] == {
        "seed": 0,
        "temperature": 0.0,
        "top_k": 40,
        "top_p": 0.9,
        "min_p": 0.05,
        "num_predict": 1536,
        "num_ctx": 8192,
        "stop": "ignored",
    }


@pytest.mark.parametrize(
    "suffix", ["", "/", "/api/generate", "/api/generate/", "/api/chat", "/api/tags"]
)
def test_health_uses_base_url_for_configured_ollama_endpoints(monkeypatch, suffix):
    response = Mock()
    response.json.return_value = {"models": [{"name": "llama3.1:8b"}]}
    get = Mock(return_value=response)
    monkeypatch.setattr("prompt_based.infrastructure.ollama_client.requests.get", get)
    client = OllamaClient(
        OllamaClientConfig(
            url="http://ollama:11434" + suffix,
            model="llama3.1:8b",
            options=OllamaOptions(),
            timeout_seconds=30,
        )
    )
    assert client.health_check()["status"] == "ok"
    get.assert_called_once_with("http://ollama:11434/api/tags", timeout=5)


@pytest.mark.parametrize("value", ["nan", "inf", "-inf"])
def test_non_finite_generation_options_use_finite_defaults(monkeypatch, value):
    for name in ("OLLAMA_TEMPERATURE", "OLLAMA_TOP_P", "OLLAMA_MIN_P"):
        monkeypatch.setenv(name, value)
    options = OllamaClientConfig.from_env().options.to_payload()
    assert options["temperature"] == 0.0
    assert options["top_p"] == 1.0
    assert options["min_p"] == 0.0
    json.dumps(options, allow_nan=False)


@pytest.mark.parametrize("value", ["0", "-1", "invalid", "nan", "inf", "-inf", ""])
def test_non_positive_or_invalid_ollama_timeout_uses_default(monkeypatch, value):
    monkeypatch.setenv("OLLAMA_TIMEOUT_SECONDS", value)
    assert OllamaClientConfig.from_env().timeout_seconds == 3600


def test_zero_generation_settings_remain_zero(monkeypatch):
    settings = {
        "seed": "OLLAMA_SEED",
        "temperature": "OLLAMA_TEMPERATURE",
        "top_k": "OLLAMA_TOP_K",
        "top_p": "OLLAMA_TOP_P",
        "min_p": "OLLAMA_MIN_P",
        "num_predict": "OLLAMA_NUM_PREDICT",
        "num_ctx": "OLLAMA_NUM_CTX",
    }
    for name in settings.values():
        monkeypatch.setenv(name, "0")
    options = OllamaClientConfig.from_env().options.to_payload()
    assert {key: options[key] for key in settings} == dict.fromkeys(settings, 0)


def test_default_profile_is_forwarded_unchanged_for_initial_and_retry(monkeypatch):
    for name in tuple(os.environ):
        if name.startswith("OLLAMA_"):
            monkeypatch.delenv(name)
    config = OllamaClientConfig.from_env()
    response = Mock()
    response.json.return_value = {"response": "model response"}
    post = Mock(return_value=response)
    monkeypatch.setattr("prompt_based.infrastructure.ollama_client.requests.post", post)
    client = OllamaClient(config)

    client.generate(system_prompt="System", prompt="Initial extraction")
    client.generate(system_prompt="System", prompt="Correct the previous response")

    assert post.call_count == 2
    for call in post.call_args_list:
        assert call.kwargs["timeout"] == 3600
        assert call.kwargs["json"]["model"] == "llama3.1:8b"
        assert call.kwargs["json"]["options"] == {
            "seed": 42,
            "temperature": 0.0,
            "top_k": 1,
            "top_p": 1.0,
            "min_p": 0.0,
            "num_predict": 2048,
            "num_ctx": 8192,
        }


@pytest.mark.parametrize("value", [None, "", "END", " END#marker ", "   "])
def test_stop_matches_the_optional_literal_environment_value(monkeypatch, value):
    if value is None:
        monkeypatch.delenv("OLLAMA_STOP", raising=False)
    else:
        monkeypatch.setenv("OLLAMA_STOP", value)
    config = OllamaClientConfig.from_env()
    expected = value or None

    assert config.options.stop == expected
    if expected is None:
        assert "stop" not in config.options.to_payload()
    else:
        assert config.options.to_payload()["stop"] == expected
