"""FastAPI composition, CORS, and shared error handling."""

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import psycopg

from backend.app.config import cors_origins
from backend.app.products.router import router as products_router
from backend.app.recommendations.router import router as recommendations_router

app = FastAPI(title="Recommendation System API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=cors_origins(), allow_methods=["GET"])
app.include_router(products_router)
app.include_router(recommendations_router)
logger = logging.getLogger(__name__)

DIST = Path(__file__).resolve().parents[2]/'frontend/dist'


@app.get('/', include_in_schema=False)
@app.get('/explore', include_in_schema=False)
@app.get('/models', include_in_schema=False)
@app.get('/products/{asin}', include_in_schema=False)
def frontend(asin: str = ''):
    if not (DIST/'index.html').is_file():
        return JSONResponse(status_code=503, content={'detail': 'Build frontend before opening the local web'})
    return FileResponse(DIST/'index.html')


app.mount('/assets', StaticFiles(directory=DIST/'assets', check_dir=False), name='assets')


@app.exception_handler(psycopg.Error)
async def database_error_handler(request, exc):
    """Hide database internals from clients while retaining server diagnostics."""
    logger.exception("Product database request failed", exc_info=exc)
    return JSONResponse(status_code=503, content={"detail": "Product service unavailable"})


