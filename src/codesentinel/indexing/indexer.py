"""Stage 2: index a local repository into Qdrant.

Walk source files under *repo_path*, chunk with SentenceSplitter, embed
with Ollama in small batches, and upsert into Qdrant.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

from llama_index.core import Document, VectorStoreIndex
from llama_index.core.node_parser import SentenceSplitter
from llama_index.embeddings.ollama import OllamaEmbedding
from llama_index.vector_stores.qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams

from codesentinel.config import Settings

log = logging.getLogger(__name__)

# Directories to skip entirely
_SKIP_DIRS = {
    ".venv", "venv", ".env", "node_modules", "__pycache__",
    ".git", ".mypy_cache", ".pytest_cache", ".ruff_cache",
    "dist", "build", ".eggs", "*.egg-info",
}

# File extensions to skip (binaries, locks, etc.)
_SKIP_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".pdf",
    ".zip", ".tar", ".gz", ".lock", ".bin", ".exe", ".whl",
    ".pyc", ".pyo", ".so", ".dll", ".db", ".sqlite",
}

# Only index these source/text extensions
_INDEX_EXTS = {
    ".py", ".js", ".ts", ".tsx", ".jsx", ".java", ".go", ".rs",
    ".c", ".cpp", ".h", ".cs", ".rb", ".php", ".swift", ".kt",
    ".md", ".txt", ".yaml", ".yml", ".toml", ".json", ".html",
    ".css", ".sh", ".bash",
}

# Batch size: number of documents embedded per LlamaIndex call
_BATCH_SIZE = 20


def _collect_files(repo_path: Path) -> list[Path]:
    """Walk repo_path and return indexable source files, skipping noise dirs."""
    files = []
    for p in repo_path.rglob("*"):
        if not p.is_file():
            continue
        # Skip if any parent directory is in the skip list
        parts = {part.lower() for part in p.relative_to(repo_path).parts}
        if parts & _SKIP_DIRS:
            continue
        if p.suffix.lower() not in _INDEX_EXTS:
            continue
        # Skip very large files (> 500 KB)
        try:
            if p.stat().st_size > 500_000:
                log.debug("Skipping large file %s", p)
                continue
        except OSError:
            continue
        files.append(p)
    return files


def _load_document(path: Path) -> Document | None:
    """Read a file and return a LlamaIndex Document, or None on error."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
        if not text.strip():
            return None
        return Document(text=text, metadata={"file_path": str(path)})
    except OSError as exc:
        log.debug("Could not read %s: %s", path, exc)
        return None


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
    """Chunk, embed and store source files under *repo_path* in batches.

    Returns the number of nodes (chunks) indexed.
    """
    # Raise recursion limit slightly to handle deep call stacks in LlamaIndex
    sys.setrecursionlimit(5000)

    repo_path = repo_path.resolve()
    log.info("Indexing repository at %s", repo_path)

    files = _collect_files(repo_path)
    if not files:
        log.warning("No indexable files found under %s", repo_path)
        return 0
    log.info("Found %d indexable files", len(files))

    # --- Embed model ----------------------------------------------------------
    embed_model = OllamaEmbedding(
        model_name=settings.embed_model,
        base_url=settings.ollama_base_url,
    )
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
    splitter = SentenceSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )

    # --- Index in batches to avoid recursion / memory issues ------------------
    total_batches = (len(files) + _BATCH_SIZE - 1) // _BATCH_SIZE
    for batch_num, i in enumerate(range(0, len(files), _BATCH_SIZE), start=1):
        batch = files[i: i + _BATCH_SIZE]
        docs = [d for f in batch if (d := _load_document(f)) is not None]
        if not docs:
            continue
        log.info("Batch %d/%d — %d docs", batch_num, total_batches, len(docs))
        VectorStoreIndex.from_documents(
            docs,
            transformations=[splitter],
            embed_model=embed_model,
            vector_store=vector_store,
            show_progress=False,
        )

    node_count = qclient.count(settings.qdrant_collection).count
    log.info("Indexed %d chunks into collection %r", node_count, settings.qdrant_collection)
    return node_count
