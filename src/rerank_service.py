"""Creator-commerce search reranking with a small, typed workflow."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    """A business response returned by the API envelope."""

    def __init__(self, code: str, detail: Any, status: int) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class AssetCandidate:
    asset_id: str
    title: str
    description: str
    delivery_state: str
    subscriber_update: str

    def search_text(self) -> str:
        return f"{self.title}. {self.description}. {self.subscriber_update}"


@dataclass(frozen=True)
class RerankRequest:
    query: str
    candidates: list[AssetCandidate]
    top_k: int = 3


@dataclass(frozen=True)
class RankedAsset:
    asset_id: str
    title: str
    score: float
    delivery_state: str


class InfraiRerankClient:
    """Tiny HTTP client that follows the envelope-first API contract."""

    def __init__(self, api_key: str | None = None, base_url: str = "https://api.infrai.cc") -> None:
        self.api_key = api_key or os.environ.get("INFRAI_API_KEY", "")
        self.base_url = base_url.rstrip("/")

    def rerank(self, request: RerankRequest, model: str = "auto", vendor: str = "cohere") -> list[RankedAsset]:
        if not self.api_key:
            raise ValueError("INFRAI_API_KEY is required")
        payload = {
            "query": request.query,
            "candidates": [candidate.search_text() for candidate in request.candidates],
            "top_k": request.top_k,
            "model": model,
            "vendor": vendor,
        }
        envelope = self._post("/v1/ai/rerank", payload)
        rows = envelope.get("data", [])
        if isinstance(rows, dict):
            rows = rows.get("results", [])
        ranked: list[RankedAsset] = []
        for row in rows:
            index = int(row.get("index", 0))
            candidate = request.candidates[index]
            ranked.append(RankedAsset(candidate.asset_id, candidate.title, float(row.get("relevance_score", 0.0)), candidate.delivery_state))
        return ranked

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        body = json.dumps(payload).encode("utf-8")
        for attempt in range(4):
            request = Request(
                f"{self.base_url}{path}",
                data=body,
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urlopen(request, timeout=30) as response:
                    status = response.status
                    raw = response.read()
            except HTTPError as error:
                status = error.code
                raw = error.read()
                if status == 429 and attempt < 3:
                    retry_after = error.headers.get("Retry-After")
                    time.sleep(float(retry_after) if retry_after else 2**attempt)
                    continue
            except URLError as error:
                raise ConnectionError(str(error)) from error
            envelope = json.loads(raw.decode("utf-8"))
            if not envelope.get("ok"):
                detail = envelope.get("error", {})
                raise InfraiError(str(detail.get("code", "REQUEST_REJECTED")), detail, status)
            if status >= 500:
                raise ConnectionError(f"service returned HTTP {status}")
            return envelope
        raise ConnectionError("retry budget exhausted")


def local_decision(request: RerankRequest) -> list[RankedAsset]:
    """Deterministic local policy used by the focused test and dry-run example."""
    terms = set(request.query.lower().split())
    scored: list[RankedAsset] = []
    for candidate in request.candidates:
        words = set(candidate.search_text().lower().split())
        score = float(len(terms & words))
        scored.append(RankedAsset(candidate.asset_id, candidate.title, score, candidate.delivery_state))
    return sorted(scored, key=lambda item: (-item.score, item.title))[: request.top_k]


def example_request() -> RerankRequest:
    return RerankRequest(
        query="cross encoder reranking for creator api",
        candidates=[
            AssetCandidate("guide-1", "Cross encoder reranking", "Python guide for a creator search API", "ready", "New lesson available"),
            AssetCandidate("guide-2", "Digital asset delivery", "Signed download delivery for subscribers", "processing", "Delivery update pending"),
            AssetCandidate("guide-3", "Subscriber updates", "Notify subscribers after content processing", "ready", "New lesson available"),
        ],
    )


if __name__ == "__main__":
    request = example_request()
    if os.environ.get("INFRAI_API_KEY"):
        result = InfraiRerankClient().rerank(request)
    else:
        result = local_decision(request)
    print(json.dumps([item.__dict__ for item in result], indent=2))
