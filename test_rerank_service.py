from src.rerank_service import example_request, local_decision


def test_creator_api_query_prefers_relevant_ready_asset() -> None:
    ranked = local_decision(example_request())

    assert ranked[0].asset_id == "guide-1"
    assert ranked[0].title == "Cross encoder reranking"
    assert ranked[0].delivery_state == "ready"
    assert [item.asset_id for item in ranked] == ["guide-1", "guide-2", "guide-3"]
