"""Xử lý lỗi dịch vụ chung, không lộ chi tiết nội bộ trong HTTP response."""

import logging

from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


async def database_error_handler(request, exc):
    """Ẩn chi tiết lỗi PostgreSQL/pool khỏi client.
    """
    logger.error('Product database request failed', exc_info=exc)
    return JSONResponse(status_code=503, content={'detail': 'Product service unavailable'})
