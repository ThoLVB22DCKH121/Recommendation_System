"""Product response contracts and metadata presentation."""

from decimal import Decimal
from typing import Any

from pydantic import BaseModel


class ProductCard(BaseModel):
    parent_asin: str
    title: str
    store: str | None
    main_category: str | None
    average_rating: float
    rating_number: int
    price: Decimal | None
    image_url: str | None
    image_urls: list[str]


class ProductDetail(ProductCard):
    categories: list[str]
    features: list[str]
    description: list[str]
    images: list[dict[str, Any]]
    details: dict[str, Any]


class ProductPage(BaseModel):
    items: list[ProductCard]
    page: int
    page_size: int
    total: int
    total_pages: int


def present_product(row):
    """Chuẩn bị tên và ảnh đại diện, giữ nguyên metadata gốc.

    Đầu vào: row: dict có images, title, parent_asin.
    Đầu ra: Dict có ảnh chính và image_urls cho preview; mỗi ảnh chọn một URL HTTP(S), ưu tiên MAIN.
    """
    product = dict(row)
    images = sorted(product["images"], key=lambda image: image.get("variant") != "MAIN")
    # Chỉ gửi một độ phân giải cho mỗi ảnh, tránh slideshow lặp các bản cùng ảnh.
    urls = [next((image[key] for key in ("hi_res", "large", "thumb")
                  if isinstance(image.get(key), str) and image[key].startswith(("https://", "http://"))),
                 None) for image in images]
    product["image_urls"] = list(dict.fromkeys(url for url in urls if url))
    product["image_url"] = next(iter(product["image_urls"]), None)
    product["title"] = product["title"].strip() or product["parent_asin"]
    return product


