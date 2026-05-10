from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "ACS RAG Backend"
    environment: str = "development"
    api_cors_origins: str = "http://localhost:3000"

    mongo_uri: str = "mongodb://localhost:27017"
    mongo_db_name: str = "acs_rag"
    mongo_vector_index: str = "chunk_vector_index"

    embedding_model: str = "BAAI/bge-large-en-v1.5"
    embedding_dimension: int = 1024
    reranker_model: str = "ms-marco-MiniLM-L-12-v2"

    groq_api_key: str | None = None
    chat_model: str = "llama-3.3-70b-versatile"
    vision_model: str = "meta-llama/llama-4-scout-17b-16e-instruct"

    max_upload_mb: int = 25
    store_original_files: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.api_cors_origins.split(",")
            if origin.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
