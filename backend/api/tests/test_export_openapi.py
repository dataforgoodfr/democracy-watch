from backend.api.scripts.export_openapi import build_document


def test_build_document_lists_routes():
    document = build_document()
    assert document["openapi"].startswith("3.")
    assert "/health" in document["paths"]
