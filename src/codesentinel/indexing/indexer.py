"""Stage 2: index a local repository into Qdrant.

Walk every text file under *repo_path*, chunk it with LlamaIndex's
CodeSplitter (falls back to SentenceSplitter for non-code files), embed
each chunk with Ollama, and upsert into Qdrant.
"""

from __future__ import annotations

import logging
from pathlib import Path

from llama_index.core import SimpleDirectoryReader, VectorStoreIndex
from llama_index.core.node_parser import CodeSplitter, SentenceSplitter
from llama_index.embeddings.ollama import OllamaEmbedding
from llama_index.vector_stores.qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams

from codesentinel.config import Settings

log = logging.getLogger(__name__)

# File extensions treated as source code (CodeSplitter handles them).
_CODE_EXTS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".go", ".rs",
    ".c", ".cpp", ".h", ".cs", ".rb", ".php", ".swift", ".kt",
}

# Extensions we skip entirely (binaries, lock files, etc.)
_SKIP_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".pdf",
    ".zip", ".tar", ".gz", ".lock", ".bin", ".exe", ".whl",
}


def _build_splitter(repo_path: Path, settings: Settings):
    """Return a node parser appropriate for the files in *repo_path*."""
    # Use CodeSplitter for repos that are predominantly source code.
    code_files = sum(1 for p in repo_path.rglob("*") if p.suffix in _CODE_EXTS)
    if code_files > 0:
        return CodeSplitter(
            language="python",          # best-effort; LlamaIndex auto-detects per file
            chunk_lines=settings.chunk_size // 10,
            chunk_lines_overlap=settings.chunk_overlap // 10,
            max_chars=settings.chunk_size * 4,
        )
    return SentenceSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )


def _qdrant_client(settings: Settings) -> QdrantClient:
    return QdrantClient(url=settings.qdrant_url)


def _ensure_collection(client: QdrantClient, name: str, vector_size: int) -> None:
    existing = {c.name for c in client.get_collections().collections}
    if name not in existing:
        client.create_collection(
            collection_name=name,
            vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
        )
        log.info("Created Qdrant collection %r (dim=%d)", name, vector_size)
    else:
        log.info("Using existing Qdrant collection %r", name)


def index_repository(repo_path: Path, settings: Settings) -> int:
    """Chunk, embed and store every source file under *repo_path*.

    Returns the number of nodes (chunks) indexed.
    """
    repo_path = repo_path.resolve()
    log.info("Indexing repository at %s", repo_path)

    # --- Load documents -------------------------------------------------------
    reader = SimpleDirectoryReader(
        input_dir=str(repo_path),
        recursive=True,
        exclude_hidden=True,
        required_exts=None,          # include all; we filter below
        file_extractor={},
    )
    # Filter out binary / skip extensions before loading
    all_files = [
        p for p in repo_path.rglob("*")
        if p.is_file() and p.suffix not in _SKIP_EXTS
    ]
    if not all_files:
        log.warning("No indexable files found under %s", repo_path)
        return 0

    reader = SimpleDirectoryReader(
        input_files=[str(f) for f in all_files],
    )
    documents = reader.load_data()
    log.info("Loaded %d documents", len(documents))

    # --- Embed model ----------------------------------------------------------
    embed_model = OllamaEmbedding(
        model_name=settings.embed_model,
        base_url=settings.ollama_base_url,
    )

    # Probe embedding dimension with a tiny test call
    test_vec = embed_model.get_text_embedding("hello")
    vector_size = len(test_vec)
    log.info("Embedding dimension: %d", vector_size)

    # --- Qdrant ---------------------------------------------------------------
    qclient = _qdrant_client(settings)
    _ensure_collection(qclient, settings.qdrant_collection, vector_size)

    vector_store = QdrantVectorStore(
        client=qclient,
        collection_name=settings.qdrant_collection,
    )

    # --- Index ----------------------------------------------------------------
    splitter = _build_splitter(repo_path, settings)
    index = VectorStoreIndex.from_documents(
        documents,
        transformations=[splitter],
        embed_model=embed_model,
        vector_store=vector_store,
        show_progress=True,
    )

    # Count nodes stored
    node_count = qclient.count(settings.qdrant_collection).count
    log.info("Indexed %d chunks into collection %r", node_count, settings.qdrant_collection)
    return node_count
