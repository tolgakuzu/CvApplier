"""Fictional public feed and Claude responses, routed only to in-memory HTTPX handlers."""

import json
from pathlib import Path

import httpx
from anthropic import Anthropic

from .models import DirectEvaluation, JobPosting

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def fixture(name):
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


def load_feed():
    def listing(request):
        if (
            request.method != "GET"
            or str(request.url) != "https://board.example/listings"
        ):
            raise ValueError("Unrecognized fixture URL")
        return httpx.Response(200, json=fixture("postings.json"))

    with httpx.Client(
        transport=httpx.MockTransport(listing), trust_env=False
    ) as client:
        response = client.get("https://board.example/listings")
        response.raise_for_status()
        return [JobPosting.model_validate(row) for row in response.json()]


def evaluate(job, cv):
    """Exercise the real SDK parser with a fixed response for each sample URL.

    The mock deliberately ignores changes to the CV. This lets us test what
    the local verifier does when a model claims something unsupported.
    """

    def answer(request):
        if (
            request.method != "POST"
            or request.url.host != "model.example"
            or request.url.path != "/v1/messages"
        ):
            raise ValueError("Unrecognized mock request")
        posted = json.loads(request.content)
        role = json.loads(posted["messages"][0]["content"])["url"]
        return httpx.Response(
            200,
            json={
                "id": "msg_fixture",
                "type": "message",
                "role": "assistant",
                "model": posted["model"],
                "stop_reason": "end_turn",
                "stop_sequence": None,
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(fixture("responses.json")[role]),
                    }
                ],
                "usage": {"input_tokens": 0, "output_tokens": 0},
            },
        )

    transport = httpx.MockTransport(answer)
    with Anthropic(
        api_key="fixture-only",
        base_url="https://model.example",
        max_retries=0,
        http_client=httpx.Client(transport=transport, trust_env=False),
    ) as client:
        response = client.messages.parse(
            model="claude-sonnet-5",
            max_tokens=8192,
            system="Compare the posting with this fictional CV. Quote exact evidence. "
            + json.dumps(cv),
            messages=[{"role": "user", "content": job.model_dump_json()}],
            output_format=DirectEvaluation,
        )
    if response.parsed_output is None:
        raise ValueError("Expected a structured assessment")
    return response.parsed_output
