from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', extra='ignore')

    litellm_base_url: str = 'http://localhost:4010/'
    litellm_api_key: str = 'sk-gigachat-local'
    litellm_model: str = 'gigachat/GigaChat-Max'
    litellm_small_model: str = 'gigachat/GigaChat'
    litellm_temperature: float = 0.0
    litellm_max_tokens: int = 8192

    neo4j_uri: str = 'bolt://localhost:7687'
    neo4j_user: str = 'neo4j'
    neo4j_password: str = 'Dm1003889!'
    neo4j_database: str = 'neo4j'

    embedder_model: str = 'sentence-transformers/LaBSE'
    embedding_dim: int = 768

    qdrant_url: str = 'http://localhost:6333'
    qdrant_api_key: str | None = None

    mocks_dir: Path = Path('./app/mocks')
    outputs_dir: Path = Path('./outputs')

    log_level: str = 'INFO'
    semaphore_limit: int = 4

    communities_rebuild_every_n_docs: int = 20

    promotion_volume_threshold: int = 10


settings = Settings()
