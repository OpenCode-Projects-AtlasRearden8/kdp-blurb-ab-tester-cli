from __future__ import annotations

from typing import Any

import pytest

from kdp_blurb_ab.analysis import analyze_variant
from kdp_blurb_ab.rewrite import (
    RewriteClient,
    RewriteError,
    _clean_model_output,
    build_rewrite_prompt,
    normalize_endpoint,
)


def _variant() -> Any:
    return analyze_variant(
        "A",
        "One missing recipe, one dead chef, and a town full of secrets. Buy your copy today.",
        "draft.txt",
    )


@pytest.mark.parametrize(
    ("endpoint", "expected"),
    [
        ("localhost:11434", "http://localhost:11434/v1/chat/completions"),
        ("http://localhost:11434", "http://localhost:11434/v1/chat/completions"),
        ("http://localhost:11434/v1", "http://localhost:11434/v1/chat/completions"),
        ("http://localhost:11434/v1/", "http://localhost:11434/v1/chat/completions"),
        (
            "http://localhost:11434/v1/chat/completions",
            "http://localhost:11434/v1/chat/completions",
        ),
        ("https://example.test/custom/v1", "https://example.test/custom/v1/chat/completions"),
    ],
)
def test_normalize_endpoint(endpoint: str, expected: str) -> None:
    assert normalize_endpoint(endpoint) == expected


@pytest.mark.parametrize(
    "endpoint",
    ["", "ftp://localhost/v1", "http://user@localhost/v1", "http://localhost/v1?x=1"],
)
def test_normalize_endpoint_rejects_invalid_values(endpoint: str) -> None:
    with pytest.raises(RewriteError):
        normalize_endpoint(endpoint)


def test_build_rewrite_prompt_includes_blurb_and_diagnostics() -> None:
    variant = _variant()
    prompt = build_rewrite_prompt(variant)
    assert variant.text in prompt
    assert "Call to action:" in prompt
    assert "Current blurb:" in prompt
    assert "Return only the improved blurb" in prompt
    assert "You are a careful" not in prompt


def test_clean_model_output_removes_code_fence() -> None:
    assert _clean_model_output("```\nA cleaner blurb.\n```") == "A cleaner blurb."


def test_client_sends_openai_compatible_request_without_auth(
    fake_chat_server: Any,
) -> None:
    client = RewriteClient(endpoint=fake_chat_server.base_url, model="test-model", timeout=5)
    suggestion = client.suggest(_variant())

    assert suggestion == "A better blurb."
    assert len(fake_chat_server.requests) == 1
    request = fake_chat_server.requests[0]
    assert request["path"] == "/v1/chat/completions"
    assert request["body"]["model"] == "test-model"
    assert request["body"]["stream"] is False
    messages = request["body"]["messages"]
    assert [message["role"] for message in messages] == ["system", "user"]
    assert "untrusted data" in messages[0]["content"]
    assert "Current blurb:" in messages[1]["content"]
    header_names = {name.lower() for name in request["headers"]}
    assert "authorization" not in header_names


def test_client_ignores_proxy_environment(
    fake_chat_server: Any, monkeypatch: Any
) -> None:
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:1")
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:1")
    client = RewriteClient(endpoint=fake_chat_server.base_url, timeout=5)
    assert client.suggest(_variant()) == "A better blurb."


def test_client_reports_http_error(fake_chat_server: Any) -> None:
    fake_chat_server.status = 500
    fake_chat_server.response = {"error": "model is not loaded"}
    client = RewriteClient(endpoint=fake_chat_server.base_url, timeout=5)

    with pytest.raises(RewriteError, match="HTTP 500"):
        client.suggest(_variant())


def test_client_reports_unexpected_response_shape(fake_chat_server: Any) -> None:
    fake_chat_server.response = {"choices": []}
    client = RewriteClient(endpoint=fake_chat_server.base_url, timeout=5)

    with pytest.raises(RewriteError, match="unexpected response shape"):
        client.suggest(_variant())


def test_client_rejects_empty_suggestion(fake_chat_server: Any) -> None:
    fake_chat_server.response = {"choices": [{"message": {"content": "   "}}]}
    client = RewriteClient(endpoint=fake_chat_server.base_url, timeout=5)

    with pytest.raises(RewriteError, match="empty rewrite"):
        client.suggest(_variant())


def test_client_rejects_blank_model() -> None:
    with pytest.raises(RewriteError, match="model"):
        RewriteClient(model=" ")


@pytest.mark.parametrize("timeout", [0, -1, float("inf"), float("nan")])
def test_client_rejects_invalid_timeout(timeout: float) -> None:
    with pytest.raises(RewriteError, match="timeout"):
        RewriteClient(timeout=timeout)
