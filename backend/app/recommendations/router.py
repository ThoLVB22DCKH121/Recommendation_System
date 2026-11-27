"""Automatic guest recommendations and explicitly enabled dataset-user demos."""

import logging
from typing import Annotated, Literal
import csv
import json
import hashlib

from fastapi import APIRouter, Depends, HTTPException, Query, Response
import psycopg

from backend.app.config import recommendation_demo_enabled, gru_artifacts
from backend.app.database import get_connection
from backend.app.recommendations.schemas import DemoSettings, DemoUsers, RecommendationPage
from backend.app.recommendations.service import ModelUnavailable, recommend, get_model

router = APIRouter(prefix="/api/recommendations")
logger = logging.getLogger(__name__)


@router.get("/demo-settings", response_model=DemoSettings)
def demo_settings(response: Response):
    response.headers["Cache-Control"] = "no-store"
    return {"enabled": recommendation_demo_enabled()}


@router.get("", response_model=RecommendationPage)
def recommendations(
    response: Response,
    connection: Annotated[psycopg.Connection, Depends(get_connection)],
    limit: Annotated[int, Query(ge=1, le=50)] = 8,
    user_id: Annotated[str | None, Query(min_length=1, max_length=100, pattern=r"^[^\s\x00]+$")] = None,
    model: Literal['lightgcn', 'gru4rec'] = 'lightgcn',
):
    """Without user_id, serve cold-start ranking; user_id is only a demo override."""
    response.headers["Cache-Control"] = "no-store"
    if user_id and not recommendation_demo_enabled():
        raise HTTPException(status_code=403, detail="Dataset-user demo is disabled")
    try:
        return recommend(connection, user_id, limit, model=model)
    except ModelUnavailable:
        logger.exception("Recommendation artifact loading or inference failed")
        raise HTTPException(status_code=503, detail="Recommendation model unavailable") from None


@router.get('/models')
def models():
    return {'models': [
        {'id': 'lightgcn', 'name': 'LightGCN', 'input': 'user_id', 'seen_policy': 'exclude_train_seen'},
        {'id': 'gru4rec', 'name': 'GRU4Rec-style', 'input': 'chronological_train_history', 'seen_policy': 'keep_seen'},
    ]}


@router.get('/gru-metrics')
def gru_metrics():
    """Frozen offline report; serving requests never evaluate test users or retrain."""
    directory = gru_artifacts()
    try:
        config = json.loads((directory/'config.json').read_text(encoding='utf-8'))
        for name in ('final_test_metrics.csv', 'final_test_summary.csv'):
            with (directory/name).open('rb') as stream:
                if hashlib.file_digest(stream, 'sha256').hexdigest() != config['files'][name]:
                    raise ValueError('Frozen metric report has changed')
        with (directory/'final_test_metrics.csv').open(encoding='utf-8') as stream:
            rows = list(csv.DictReader(stream))
        with (directory/'final_test_summary.csv').open(encoding='utf-8') as stream:
            summary = next(csv.DictReader(stream))
        fields = ['Recall@1', 'Recall@10', 'NDCG@10', 'Recall@20', 'NDCG@20']
        return {'model': 'GRU4Rec-style', 'test_samples': 94262, 'candidate_items': config['n_items'],
                'runs': [{'model': row['model'], 'seed': int(float(row['seed'])) if row['seed'] else None,
                          **{field: float(row[field]) for field in fields}} for row in rows],
                'summary': {key: float(value) for key, value in summary.items() if key not in ('recipe',)},
                'protocol': {'source': 'frozen_notebook04_test_ranks', 'targets_per_sample': 1,
                             'exclude_seen': False, 'selection': 'validation Recall@1; tie-break NDCG@10'},
                'comparison_note': 'LightGCN filters train-seen items. Confirm the same evaluation protocol before comparing models.'}
    except (OSError, ValueError, KeyError, StopIteration) as exc:
        logger.exception('Frozen GRU metrics unavailable')
        raise HTTPException(503, 'GRU metrics unavailable') from exc


@router.get("/demo-users", response_model=DemoUsers)
def demo_users(
    response: Response,
    q: Annotated[str, Query(max_length=100, pattern=r"^[^\x00]*$")] = "",
    offset: Annotated[int, Query(ge=0, le=1000000)] = 0,
):
    """Return at most 50 real dataset IDs; never expose this list outside demo mode."""
    if not recommendation_demo_enabled():
        raise HTTPException(status_code=403, detail="Dataset-user demo is disabled")
    response.headers["Cache-Control"] = "no-store"
    try:
        term = q.strip().casefold()
        users = [user for user in get_model().user_indices if term in user.casefold()]
    except ModelUnavailable:
        logger.exception("Demo user list unavailable")
        raise HTTPException(status_code=503, detail="Recommendation model unavailable") from None
    end = offset + 50
    return {"users": users[offset:end], "total": len(users),
            "next_offset": end if end < len(users) else None}
