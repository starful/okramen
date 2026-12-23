"""OK Ramen settings and paths."""

from __future__ import annotations

import os

SITE_URL = os.environ.get("SITE_URL", "https://okramen.net").rstrip("/")
GCS_ASSET_PREFIX = "okramen"
FAMILY_SITE_ID = "okramen"
AGODA_SITE_CID = "1976212"  # Agoda Partners ID of this site

# [설정] 경로 설정
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, 'static')
DATA_FILE = os.path.join(STATIC_DIR, 'json', 'ramen_data.json') 
CONTENT_DIR = os.path.join(BASE_DIR, 'content')
GUIDE_DIR = os.path.join(CONTENT_DIR, 'guides')

# GSC priority shops: internal linking + homepage spotlight (P1/P4)
FEATURED_RAMEN_IDS = [
    "honke_daiichi-asahi_en",
    "menya_musashi_shinjuku_en",
    "ramen_shingen_en",
    "bankara_ramen_en",
    "muteppou_kyoto_en",
    "fuunji_shinjuku_en",
]


GUIDE_RELATED_SHOPS = {
    "regional_ramen_en": [
        "honke_daiichi-asahi_en",
        "ramen_shingen_en",
        "kitakata_ramen_bannai_en",
        "menya_musashi_shinjuku_en",
    ],
    "regional_ramen_ko": [
        "honke_daiichi-asahi_ko",
        "ramen_shingen_ko",
        "kitakata_ramen_bannai_ko",
    ],
    "tonkotsu_intensity_en": [
        "muteppou_kyoto_en",
        "menya_musashi_shinjuku_en",
        "bankara_ramen_en",
    ],
    "tonkotsu_intensity_ko": ["muteppou_kyoto_ko", "bankara_ramen_ko"],
    "tsukemen_art_en": ["fuunji_shinjuku_en"],
    "tsukemen_art_ko": ["fuunji_shinjuku_ko"],
    "ramen_etiquette_en": ["fuunji_shinjuku_en", "menya_musashi_shinjuku_en"],
    "chashu_styles_en": ["honke_daiichi-asahi_en", "bankara_ramen_en"],
}
