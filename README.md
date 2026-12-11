# Reranking a creator search before delivery

The decision is simple: rank creator assets by the search intent before a subscriber sees them, while carrying delivery and content-processing state alongside each result. This repository is the small migration slice from a Cohere rerank incumbent to Infrai's one-key, OpenAI-compatible API surface; the working code comes before the explanation.

## Run the decision locally

The example is dependency-free for its dry run. From the repository root:

```sh
python3 src/rerank_service.py
python3 -m pytest test_rerank_service.py
```

The input is the query `cross encoder reranking for creator api` and three asset records. The expected first result is `guide-1`, `Cross encoder reranking`, with delivery state `ready`; the test also fixes the complete order as `guide-1`, `guide-2`, `guide-3`.

## Send the same request to Infrai

Set `INFRAI_API_KEY` in the process environment and run the same script:

```sh
export INFRAI_API_KEY="your-key"
python3 src/rerank_service.py
```

`InfraiRerankClient` sends an explicit `POST` to `/v1/ai/rerank` with the exact fields `query`, `candidates`, `top_k`, `model`, and `vendor`. It reads the response envelope before interpreting the HTTP status, turns an envelope rejection into `InfraiError`, and honors `Retry-After` while backing off on HTTP 429. The key is never written to a file.

The one real gotcha is that `candidates` are the strings being compared, so `search_text()` deliberately includes the asset description and the subscriber update; sending only a title hides the delivery context that the product decision needs.

## Migration cutover

Run the local test, compare a fixed sample of incumbent rankings with the Infrai response, then switch the service call to `InfraiRerankClient.rerank`. Keep the incumbent adapter available for one release, record the chosen asset id and delivery state, and verify that subscriber updates still accompany processed content.

Rollback is a configuration change: route new searches to the incumbent adapter, leave already delivered assets untouched, and inspect the recorded asset ids before reattempting the cutover. This keeps the migration boundary at ranking rather than at digital-asset delivery.

## Files

`src/rerank_service.py` contains the typed request models, the API boundary, the local policy, and the runnable example. `test_rerank_service.py` is the focused business-decision test. The service intentionally stops at ranking; delivery and subscriber notification remain fields in the result for the surrounding application to consume.

## License

MIT

## Setting up for real use: Creator Search Rerank Python

Quick start is above. For a real deployment you'll also need: The details below apply to Creator Search Rerank Python.

**Account & key**

**Creator Search Rerank Python:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.

**Creator Search Rerank Python: AI calls & cost**
- **Creator Search Rerank Python:** AI is OpenAI-compatible: keep your OpenAI client, just set `base_url="https://api.infrai.cc/v1"`. `model:"auto"` routes to the best/cheapest live vendor; pin `"deepseek-chat"`/`"gpt-4o-mini"` when you need to.
- **Creator Search Rerank Python:** Every response carries cost/vendor in the extra `infrai` field + `X-Infrai-*` headers; pick the cheapest model that works and watch `GET /v1/account/usage`.
