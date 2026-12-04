"""SeekDB 向量库封装：写入分块、带权限过滤的检索。"""
from __future__ import annotations

import gc
import json
from dataclasses import dataclass
from typing import Any

import pyseekdb
from pyseekdb import HNSWConfiguration
from sentence_transformers import SentenceTransformer

from app.config import (
    CHUNK_OVERLAP,
    CHUNK_SIZE,
    MODEL_PATH,
    QUERY_INSTRUCTION,
    VECTOR_COLLECTION,
    VECTOR_DATABASE,
    VECTOR_DB_PATH,
    VECTOR_DIM,
)

_model: SentenceTransformer | None = None


def get_model() -> SentenceTransformer:
    """懒加载 BGE 模型（单例，避免反复加载耗时）。"""
    global _model
    if _model is None:
        if not MODEL_PATH.exists():
            raise FileNotFoundError(f"找不到 BGE 模型：{MODEL_PATH}")
        _model = SentenceTransformer(
            str(MODEL_PATH), device="cpu", local_files_only=True
        )
    return _model


def split_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP):
    """按字符切块，返回 (index, start, end, chunk_text) 列表。"""
    if size <= 0:
        raise ValueError("chunk size 必须大于 0")
    if overlap < 0 or overlap >= size:
        raise ValueError("overlap 必须满足 0 <= overlap < size")

    chunks = []
    start = 0
    index = 0
    while start < len(text):
        end = min(start + size, len(text))
        chunks.append((index, start, end, text[start:end]))
        if end >= len(text):
            break
        start = end - overlap
        index += 1
    return chunks


class VectorStore:
    """SeekDB 封装。上下文管理器用法：

    with VectorStore() as vs:
        vs.upsert_chunks(records)
        hits = vs.search(vector, where=...)
    """

    def __init__(self) -> None:
        self._client = None
        self._admin = None
        self._collection = None

    def __enter__(self) -> "VectorStore":
        self.open()
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def open(self) -> None:
        path = str(VECTOR_DB_PATH)
        exists = VECTOR_DB_PATH.exists()

        self._admin = pyseekdb.AdminClient(path=path)
        if not exists:
            try:
                self._admin.create_database(VECTOR_DATABASE)
            except Exception:
                # 已存在则忽略
                pass

        self._client = pyseekdb.Client(path=path, database=VECTOR_DATABASE)
        try:
            self._collection = self._client.get_collection(
                name=VECTOR_COLLECTION, embedding_function=None
            )
        except Exception:
            self._collection = self._client.create_collection(
                name=VECTOR_COLLECTION,
                configuration=HNSWConfiguration(
                    dimension=VECTOR_DIM, distance="l2"
                ),
                embedding_function=None,
            )

    def close(self) -> None:
        for attr in ("_collection", "_client", "_admin"):
            setattr(self, attr, None)
        gc.collect()

    @property
    def collection(self):
        if self._collection is None:
            raise RuntimeError("向量库尚未打开")
        return self._collection

    # ---------- 写入 ----------

    def upsert_chunks(self, records: list[dict[str, Any]]) -> int:
        """写入一批分块。

        每个 record 需含：chunk_id, text, metadata
        metadata 必须包含 course_id / owner_id / scope / material_id，
        因为所有这些字段都可能出现在权限过滤条件里。
        """
        if not records:
            return 0
        model = get_model()
        texts = [r["text"] for r in records]
        vectors = model.encode(
            texts,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        ).tolist()

        self.collection.upsert(
            ids=[r["chunk_id"] for r in records],
            documents=texts,
            metadatas=[r["metadata"] for r in records],
            embeddings=vectors,
        )
        self.collection.refresh_index()
        return len(records)

    def delete_by_material(self, material_id: int) -> None:
        """删除某份资料的全部分块（资料删除或重新索引时调用）。"""
        try:
            self.collection.delete(where={"material_id": {"$eq": material_id}})
            self.collection.refresh_index()
        except Exception:
            # 无匹配分块时忽略
            pass

    def count(self) -> int:
        return self.collection.count()

    # ---------- 检索 ----------

    def search(
        self,
        query: str,
        where: dict[str, Any] | None,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """带权限过滤的向量检索。

        where 为 None 表示"无任何可见资料"，直接返回空列表，
        而不是不加过滤地检索——这是权限安全的关键分支。
        """
        if where is None:
            return []

        model = get_model()
        vector = model.encode(
            [QUERY_INSTRUCTION + query],
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )[0]

        results = self.collection.query(
            query_embeddings=vector.tolist(),
            n_results=top_k,
            where=where,
            include=["documents", "metadatas", "distances"],
        )

        hits = []
        ids = results.get("ids", [[]])[0]
        docs = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0]
        dists = results.get("distances", [[]])[0]
        for i in range(len(ids)):
            hits.append({
                "chunk_id": ids[i],
                "text": docs[i],
                "metadata": metas[i],
                "distance": dists[i],
            })
        return hits