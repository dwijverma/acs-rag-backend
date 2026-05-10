from app.db.collections import FEEDBACK, QUERY_TRACES
from app.db.mongo import get_database
from app.repositories.base import MongoRepository, serialize_doc


class QueryTraceRepository(MongoRepository):
    def __init__(self):
        super().__init__(get_database()[QUERY_TRACES])

    async def recent(self, limit: int = 50):
        return await self.list({}, limit=limit, sort=[("created_at", -1)])

    async def summary(self):
        total = await self.collection.count_documents({})
        pipeline = [
            {
                "$group": {
                    "_id": None,
                    "avg_latency_ms": {"$avg": "$latency_ms"},
                    "low_confidence_queries": {
                        "$sum": {
                            "$cond": [
                                {"$lt": [{"$max": "$reranked_results.rerank_score"}, 0.5]},
                                1,
                                0,
                            ]
                        }
                    },
                }
            }
        ]
        aggregate = [doc async for doc in self.collection.aggregate(pipeline)]
        metrics = aggregate[0] if aggregate else {}
        return {
            "total_queries": total,
            "avg_latency_ms": metrics.get("avg_latency_ms"),
            "low_confidence_queries": metrics.get("low_confidence_queries", 0),
            "top_documents": [],
        }


class FeedbackRepository(MongoRepository):
    def __init__(self):
        super().__init__(get_database()[FEEDBACK])
