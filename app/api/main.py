import logging
import logging.handlers
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.ontology_routes import router as ontology_router
from app.api.routes import router
from app.clients.hf_embedder import HuggingFaceEmbedder, HuggingFaceEmbedderConfig
from app.config import settings
from app.services.graphiti_factory import build_graphiti

_PIPELINE_LOGGERS = [
    'graphiti_core.graphiti',
    'graphiti_core.trust.applicator',
    'graphiti_core.trust.promoter',
    'graphiti_core.trust.resolver',
    'graphiti_core.utils.maintenance.edge_operations',
    'app.services.ner_processor',
]

_LOG_FORMAT = '%(asctime)s [%(levelname)s] %(name)s: %(message)s'


def _configure_logging() -> None:
    logging.basicConfig(
        level=settings.log_level,
        format=_LOG_FORMAT,
    )

    log_dir = Path('logs')
    log_dir.mkdir(exist_ok=True)
    log_path = log_dir / 'pipeline.log'

    file_handler = logging.handlers.RotatingFileHandler(
        log_path,
        maxBytes=10 * 1024 * 1024,
        backupCount=5,
        encoding='utf-8',
    )
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(logging.Formatter(_LOG_FORMAT))

    for name in _PIPELINE_LOGGERS:
        logging.getLogger(name).addHandler(file_handler)


@asynccontextmanager
async def lifespan(app: FastAPI):
    _configure_logging()
    logger = logging.getLogger(__name__)

    logger.info('Warming up embedder %s …', settings.embedder_model)
    HuggingFaceEmbedder.warmup(
        HuggingFaceEmbedderConfig(
            model_name=settings.embedder_model,
            embedding_dim=settings.embedding_dim,
        )
    )
    logger.info('Embedder ready.')

    logger.info('Building shared Graphiti instance …')
    app.state.graphiti = build_graphiti()
    logger.info('Graphiti ready.')

    try:
        yield
    finally:
        graphiti = getattr(app.state, 'graphiti', None)
        if graphiti is not None:
            await graphiti.close()


app = FastAPI(title='finalNER', version='0.1.0', lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        'http://localhost:5180',
        'http://127.0.0.1:5180',
    ],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)

app.include_router(router, prefix='/api')
app.include_router(ontology_router, prefix='/api')


@app.get('/health')
def health() -> dict:
    return {'status': 'ok'}
