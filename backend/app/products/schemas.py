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
    Đầu ra: Dict sao chép với image_url ưu tiên MAIN và banner_image_url ưu tiên ảnh 3 → 2 → 1
    theo thứ tự metadata; URL HTTP(S) hoặc None; tên rỗng thay bằng ASIN.
    """
    product = dict(row)
    product["banner_image_url"] = next((
        image[key] for image in reversed(product["images"][:3])
        for key in ("hi_res", "large", "thumb")
        if isinstance(image.get(key), str) and image[key].startswith(("https://", "http://"))
    ), None)
    images = sorted(product["images"], key=lambda image: image.get("variant") != "MAIN")
    product["image_url"] = next((
        image[key] for image in images for key in ("hi_res", "large", "thumb")
        if isinstance(image.get(key), str) and image[key].startswith(("https://", "http://"))
    ), None)
    product["title"] = product["title"].strip() or product["parent_asin"]
    return product


