import time
from functools import lru_cache

from flashrank import Ranker, RerankRequest

from app.core.config import get_settings
from app.repositories.documents import ChunkRepository
from app.repositories.traces import QueryTraceRepository
from app.repositories.users import UserRepository
from app.services.embedding_service import get_embedding_service
from app.services.llm_service import answer_to_blocks, get_llm_service


class RetrievalService:
    def __init__(self):
        self.settings = get_settings()
        self.ranker = Ranker(
            model_name=self.settings.reranker_model,
            cache_dir="./model_cache",
        )

    async def answer_query(
        self,
        query: str,
        user_id: str | None = None,
        user_email: str | None = None,
    ) -> dict:
        started = time.perf_counter()
        chunk_repo = ChunkRepository()
        trace_repo = QueryTraceRepository()
        errors = []
        user = await UserRepository().upsert_from_email(user_email)

        query_embedding = get_embedding_service().embed_query(query)
        try:
            dense_results = await chunk_repo.vector_search(
                query_embedding,
                index_name=self.settings.mongo_vector_index,
                limit=8,
            )
        except Exception as exc:
            dense_results = []
            errors.append(f"dense_retrieval_failed: {exc}")

        try:
            sparse_results = await chunk_repo.text_search(query, limit=8)
        except Exception as exc:
            sparse_results = []
            errors.append(f"sparse_retrieval_failed: {exc}")

        merged = self._merge_results(dense_results, sparse_results)
        reranked = self._rerank(query, merged, top_n=5)
        context = self._build_context(reranked)
        asset_lookup = self._asset_lookup(reranked)
        answer = await get_llm_service().answer(query, context)
        answer_blocks = answer_to_blocks(answer, asset_lookup)

        latency_ms = int((time.perf_counter() - started) * 1000)
        trace = await trace_repo.create(
            {
                "user_id": user_id or (user["_id"] if user else None),
                "user_email": user["email"] if user else user_email,
                "query": query,
                "dense_results": dense_results,
                "sparse_results": sparse_results,
                "merged_results": merged,
                "reranked_results": reranked,
                "final_context": context,
                "final_answer": answer,
                "answer_blocks": answer_blocks,
                "latency_ms": latency_ms,
                "model_names": {
                    "embedding": self.settings.embedding_model,
                    "chat": self.settings.chat_model,
                    "reranker": self.settings.reranker_model,
                },
                "errors": errors,
            }
        )
        return {
            "answer": answer,
            "answer_blocks": answer_blocks,
            "sources_used": [item["chunk_id"] for item in reranked],
            "trace_id": trace["_id"],
        }

    def _merge_results(self, dense_results: list[dict], sparse_results: list[dict]) -> list[dict]:
        merged = {}
        for result in dense_results:
            key = result["chunk_id"]
            merged[key] = {**result, "dense_score": result.get("score"), "sparse_score": None}
        for result in sparse_results:
            key = result["chunk_id"]
            if key in merged:
                merged[key]["sparse_score"] = result.get("score")
            else:
                merged[key] = {**result, "dense_score": None, "sparse_score": result.get("score")}
        return list(merged.values())

    def _rerank(self, query: str, contexts: list[dict], top_n: int) -> list[dict]:
        if not contexts:
            return []
        passages = [{"id": item["chunk_id"], "text": item["text"]} for item in contexts]
        results = self.ranker.rerank(RerankRequest(query=query, passages=passages))
        lookup = {item["chunk_id"]: item for item in contexts}
        reranked = []
        for result in results[:top_n]:
            original = lookup[result["id"]]
            reranked.append(
                {
                    **original,
                    "retrieval_score": original.get("dense_score") or original.get("sparse_score"),
                    "rerank_score": float(result["score"]),
                }
            )
        return reranked

    def _build_context(self, reranked: list[dict]) -> str:
        parts = []
        for item in reranked:
            asset_lines = []
            for asset in item.get("assets", []):
                if asset.get("asset_id"):
                    asset_lines.append(
                        f"Image asset {asset['asset_id']}: {asset.get('caption') or ''}"
                    )
            parts.append(
                "\n".join(
                    [
                        f"Chunk ID: {item['chunk_id']}",
                        f"Document: {item.get('document_name')}",
                        item["text"],
                        *asset_lines,
                    ]
                )
            )
        return "\n\n---\n\n".join(parts)

    def _asset_lookup(self, reranked: list[dict]) -> dict[str, dict]:
        lookup = {}
        for item in reranked:
            for asset in item.get("assets", []):
                asset_id = asset.get("asset_id")
                if asset_id:
                    lookup[asset_id] = asset
        return lookup


@lru_cache
def get_retrieval_service() -> RetrievalService:
    return RetrievalService()
