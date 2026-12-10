"""API mang namespace SASRecText; có thể chạy riêng hoặc include router vào dịch vụ nhóm."""
from functools import lru_cache
from pathlib import Path
import pickle
from threading import Lock
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from .ranker import SASRecTextRanker, SASRecTextUnavailable

PROJECT_DIR = Path(__file__).resolve().parents[3]
UserId = Annotated[str, Query(min_length=1, max_length=100, pattern=r'^[^\s\x00]+$')]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix='SASRECTEXT_', extra='ignore')
    artifacts: Path = PROJECT_DIR / 'ml/artifacts/sasrectext'
    history_scope: Literal['train', 'all_observed'] = 'all_observed'

    @field_validator('artifacts')
    @classmethod
    def resolve_artifacts(cls, value):
        """Đầu vào: đường dẫn artifact. Đầu ra: đường dẫn tuyệt đối tính từ gốc repo."""
        return value.resolve() if value.is_absolute() else (PROJECT_DIR / value).resolve()


_load_lock = Lock()


@lru_cache(maxsize=1)
def _load_ranker(directory, history_scope):
    """Đầu vào: thư mục và phạm vi lịch sử. Đầu ra: một SASRecText CPU; lỗi được báo riêng, không fallback."""
    try:
        return SASRecTextRanker(directory, history_scope=history_scope)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, EOFError, pickle.UnpicklingError) as exc:
        raise SASRecTextUnavailable('SASRecText artifacts are absent, corrupt or incompatible') from exc


def get_ranker():
    """Đầu vào: biến SASRECTEXT_* tùy chọn. Đầu ra: adapter SASRecText dùng chung; không đọc cấu hình mô hình khác."""
    settings = Settings()
    with _load_lock:
        return _load_ranker(settings.artifacts, settings.history_scope)


class Ranking(BaseModel):
    parent_asins: list[str] | None
    strategy: Literal['sasrectext'] = 'sasrectext'


router = APIRouter(prefix='/v1/sasrectext', tags=['SASRecText'])


@router.get('/health')
def health(ranker: SASRecTextRanker = Depends(get_ranker)):
    """Đầu vào: adapter đã nạp. Đầu ra: trạng thái thật cùng quy mô danh mục/hồ sơ."""
    return {'status': 'ok', 'strategy': 'sasrectext', 'users': len(ranker.user_indices),
            'candidate_items': len(ranker.recommender.tokens) - 1,
            'context_source': ranker.context_source, 'context_max_length': 50}


@router.get('/ranking', response_model=Ranking)
def ranking(user_id: UserId, ranker: SASRecTextRanker = Depends(get_ranker)):
    """Đầu vào: user_id. Đầu ra: toàn bộ ASIN theo thứ tự SASRecText để backend nhóm ghép metadata/phân trang."""
    return {'parent_asins': ranker.rank(user_id), 'strategy': 'sasrectext'}


@router.get('/recommendations')
def recommendations(user_id: UserId, k: Annotated[int, Query(ge=10, le=20)] = 10,
                    ranker: SASRecTextRanker = Depends(get_ranker)):
    """Đầu vào: user_id, K=10/20. Đầu ra: kết quả suy luận thật; hồ sơ lạ báo 404, không lấy kết quả mô hình khác."""
    if k not in {10, 20}:
        raise HTTPException(status_code=422, detail='K must be 10 or 20')
    rows = ranker.recommend(user_id, k=k)
    if rows is None:
        raise HTTPException(status_code=404, detail='SASRecText profile not found')
    return {'user_id': user_id, 'strategy': 'sasrectext', 'k': k, 'items': rows,
            'context_source': ranker.context_source, 'context_length': len(ranker.context_parent_asins(user_id))}


@router.get('/users')
def users(offset: Annotated[int, Query(ge=0, le=1000000)] = 0,
          ranker: SASRecTextRanker = Depends(get_ranker)):
    """Đầu vào: offset. Đầu ra: tối đa 50 hồ sơ thật của riêng SASRecText."""
    ids = list(ranker.user_indices)
    end = offset + 50
    return {'users': ids[offset:end], 'total': len(ids), 'next_offset': end if end < len(ids) else None}


@router.get('/history')
def history(user_id: UserId, ranker: SASRecTextRanker = Depends(get_ranker)):
    """Đầu vào: user_id. Đầu ra: đủ lịch sử, mới nhất số 1; ngữ cảnh riêng tối đa 50, không ghi tương tác."""
    observed = ranker.history_parent_asins(user_id)
    if observed is None:
        raise HTTPException(status_code=404, detail='SASRecText profile not found')
    context = ranker.context_parent_asins(user_id)
    return {'user_id': user_id, 'strategy': 'sasrectext', 'source': ranker.history_source,
            'total': len(observed), 'order': 'newest_first',
            'items': [{'position': index, 'parent_asin': asin} for index, asin in enumerate(reversed(observed), 1)],
            'context_parent_asins': context, 'context_order': 'oldest_first',
            'context_length': len(context), 'context_max_length': 50}


app = FastAPI(title='SASRecText + BLaIR inference component')
app.include_router(router)


@app.exception_handler(SASRecTextUnavailable)
def unavailable(request, exc):
    """Đầu vào: lỗi artifact hoặc suy luận. Đầu ra: 503 rõ ràng, không lộ đường dẫn và không trả kết quả giả."""
    return JSONResponse(status_code=503, content={'detail': 'SASRecText model unavailable'})
