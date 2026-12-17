"""Stage 4: public review_diff entry-point — drives the LangGraph multi-agent pipeline."""

from __future__ import annotations

import logging
from typing import Any

from llama_index.core import VectorStoreIndex
from llama_index.embeddings.ollama import OllamaEmbedding
from llama_index.vector_stores.qdrant import QdrantVectorStore
from qdrant_client import QdrantClient

from codesentinel.agents.graph import run_graph
from codesentinel.config import Settings
from codesentinel.diff.parser import FileDiff

log = logging.getLogger(__name__)


def _retrieve_context(query: str, settings: Settings) -> str:
    try:
        client = QdrantClient(url=settings.qdrant_url)
        existing = {c.name for c in client.get_collections().collections}
        if settings.qdrant_collection not in existing:
            return ""
        embed = OllamaEmbedding(
            model_name=settings.embed_model,
            base_url=settings.ollama_base_url,
        )
        store = QdrantVectorStore(client=client, collection_name=settings.qdrant_collection)
        index = VectorStoreIndex.from_vector_store(store, embed_model=embed)
        nodes = index.as_retriever(similarity_top_k=settings.review_context_k).retrieve(query)
        return "\n---\n".join(n.get_content() for n in nodes)
    except Exception as exc:  # noqa: BLE001
        log.warning("Context retrieval failed: %s", exc)
        return ""


def review_diff(file_diffs: list[FileDiff], settings: Settings) -> list[dict[str, Any]]:
    """Run the multi-agent LangGraph pipeline over every changed file."""
    all_findings: list[dict[str, Any]] = []
    for fd in file_diffs:
        if not fd.hunks:
            continue
        patch = f"### {fd.path}\n{fd.patch}"
        context = _retrieve_context(patch, settings)
        findings = run_graph(patch, context, fd.path, settings)
        all_findings.extend(findings)
    return all_findings
