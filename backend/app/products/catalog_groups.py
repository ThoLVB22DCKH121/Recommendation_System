"""Conservative display taxonomy; raw Amazon metadata is never rewritten."""

from enum import Enum


class CatalogGroup(str, Enum):
    switch = "switch"
    playstation = "playstation"
    xbox = "xbox"
    pc = "pc"
    controllers = "controllers"
    headsets = "headsets"
    keyboard_mouse = "keyboard_mouse"
    vr = "vr"
    retro = "retro"


GROUP_TITLES = {
    "switch": "Game Nintendo Switch", "playstation": "Game PlayStation",
    "xbox": "Game Xbox", "pc": "Game PC", "controllers": "Tay cầm chơi game",
    "headsets": "Tai nghe gaming", "keyboard_mouse": "Bàn phím và chuột gaming",
    "vr": "Thiết bị và phụ kiện VR", "retro": "Game hệ máy cũ",
}

# Only fixed application SQL is interpolated. User-selected groups are parameters.
GROUP_SQL = r"""CASE
 WHEN NOT (categories ? 'Video Games')
   OR COALESCE(main_category, '') IN ('Books', 'Movies & TV', 'Digital Music', 'Audible Audiobooks')
   OR title ~* '\m(paperback|hardcover|blu-ray|soundtrack|gift card)\M'
   OR COALESCE(details->>'Binding', '') IN ('Paperback', 'Hardcover', 'Blu-ray', 'DVD', 'Audio CD') THEN NULL
 WHEN categories ? 'Virtual Reality' THEN 'vr'
 WHEN categories ? 'Controllers' THEN 'controllers'
 WHEN categories ? 'Headsets' THEN 'headsets'
 WHEN categories ?| ARRAY['Gaming Keyboards', 'Gaming Mice'] THEN 'keyboard_mouse'
 WHEN categories ? 'Games' AND NOT (categories ? 'Accessories') THEN
   CASE WHEN categories ? 'Legacy Systems' THEN 'retro'
        WHEN categories ? 'Nintendo Switch' THEN 'switch'
        WHEN categories ?| ARRAY['PlayStation 4', 'PlayStation 5'] THEN 'playstation'
        WHEN categories ?| ARRAY['Xbox One', 'Xbox Series X & S'] THEN 'xbox'
        WHEN categories ? 'PC' THEN 'pc' END
 END"""

QUALITY_SQL = """trim(title) <> '' AND average_rating >= 4 AND rating_number >= 20
 AND jsonb_path_exists(images, '$[*] ? (@.hi_res like_regex "^https?://" ||
                                      @.large like_regex "^https?://" ||
                                      @.thumb like_regex "^https?://")')"""

# Prior: 100 reviews at 4 stars, so a handful of 5-star reviews cannot dominate.
QUALITY_SCORE_SQL = "(average_rating * rating_number + 400.0) / (rating_number + 100.0)"
