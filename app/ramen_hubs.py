"""Area hubs (/area/<slug>) and the ramen finder (/finder).

Areas are worked out from each shop's coordinates, not from the free-text
address, because addresses in the content files are written in many ways.
"""
from __future__ import annotations

try:
    from .ramen_practical import slug_to_shop_name
except ImportError:  # local script path
    from ramen_practical import slug_to_shop_name

# (slug, lat_min, lat_max, lng_min, lng_max) — checked in order.
_AREA_BOXES = [
    ("hokkaido", 41.3, 45.6, 139.3, 146.0),
    ("tokyo", 35.45, 35.85, 139.45, 139.95),
    ("fukuoka", 33.2, 34.0, 130.2, 131.0),
    ("kyoto", 34.7, 35.15, 135.65, 135.9),
    ("osaka", 34.55, 34.8, 135.35, 135.6),
]

AREA_ORDER = ["tokyo", "hokkaido", "fukuoka", "kyoto", "osaka"]

# Style filters shown in the finder, mapped to content categories.
STYLE_KEYS = ["Tonkotsu", "Shoyu", "Miso", "Shio", "Chicken", "Tsukemen"]
FEATURE_KEYS = ["Solo Friendly", "Late Night", "Vegan", "Premium"]

STYLE_LABELS = {
    "Tonkotsu": {"en": "Tonkotsu (pork bone)", "ko": "돈코츠(돼지뼈)"},
    "Shoyu": {"en": "Shoyu (soy sauce)", "ko": "쇼유(간장)"},
    "Miso": {"en": "Miso", "ko": "미소(된장)"},
    "Shio": {"en": "Shio (salt)", "ko": "시오(소금)"},
    "Chicken": {"en": "Chicken", "ko": "닭 육수"},
    "Tsukemen": {"en": "Tsukemen (dipping)", "ko": "츠케멘(찍어 먹는 라멘)"},
    "Solo Friendly": {"en": "Easy solo", "ko": "혼밥 편함"},
    "Late Night": {"en": "Late night", "ko": "심야 영업"},
    "Vegan": {"en": "Vegan option", "ko": "비건 메뉴"},
    "Premium": {"en": "Famous / premium", "ko": "유명·프리미엄"},
    "Local Gem": {"en": "Local favourite", "ko": "현지 인기"},
}


def area_for(lat, lng) -> str:
    try:
        la, ln = float(lat), float(lng)
    except (TypeError, ValueError):
        return "other"
    for slug, a, b, c, d in _AREA_BOXES:
        if a <= la <= b and c <= ln <= d:
            return slug
    return "other"


AREAS: dict[str, dict] = {
    "tokyo": {
        "name": {"en": "Tokyo", "ko": "도쿄"},
        "title": {
            "en": "Best Ramen in Tokyo: Shops by Style and Neighborhood",
            "ko": "도쿄 라멘 맛집: 스타일·동네별로 고르는 법",
        },
        "description": {
            "en": "Tokyo ramen shops on OKRamen, grouped by style — shoyu, tsukemen, tonkotsu, miso and more — with neighborhood tips and day-course guides.",
            "ko": "OKRamen에 소개한 도쿄 라멘 가게를 쇼유·츠케멘·돈코츠·미소 등 스타일별로 정리하고, 동네별로 다니는 요령과 하루 코스 가이드를 함께 안내합니다.",
        },
        "intro": {
            "en": [
                "Tokyo has no single house style. It is where every regional ramen ends up, so in one day you can eat Hakata tonkotsu, Sapporo miso and a delicate chicken shio without leaving the Yamanote Line. If there is a local classic, it is Tokyo shoyu: a clear soy-sauce broth on chicken and dried-fish stock with medium curly noodles.",
                "Tokyo is also where tsukemen (dipping noodles) took off, and where ramen first entered the Michelin Guide. The trade-off is queues: the famous shops in Shinjuku, Ikebukuro and around Tokyo Station often have lines of 30 minutes or more at lunch.",
                "Most shops sell tickets from a vending machine at the door. Pick the top-left button if you can't read the menu — it is usually the signature bowl.",
            ],
            "ko": [
                "도쿄에는 하나의 대표 스타일이 없습니다. 전국의 라멘이 모이는 곳이라, 야마노테선을 벗어나지 않고도 하루에 하카타 돈코츠, 삿포로 미소, 깔끔한 닭 시오를 모두 먹어 볼 수 있습니다. 굳이 도쿄의 고전을 꼽는다면 닭과 멸치·가쓰오 육수에 맑은 간장 국물, 중간 굵기의 꼬불면을 쓰는 '도쿄 쇼유'입니다.",
                "츠케멘(찍어 먹는 라멘)이 유행을 시작한 곳도, 라멘이 처음 미쉐린 가이드에 오른 곳도 도쿄입니다. 대신 줄이 깁니다. 신주쿠, 이케부쿠로, 도쿄역 주변의 유명 가게는 점심에 30분 이상 기다리는 일이 흔합니다.",
                "대부분 입구의 식권 자판기로 주문합니다. 메뉴를 읽기 어렵다면 왼쪽 맨 위 버튼을 누르세요. 보통 그 가게의 대표 메뉴입니다.",
            ],
        },
        "tips": {
            "en": [
                ("Shinjuku", "The densest cluster on the map — tsukemen, niboshi and late-night bowls within a few blocks."),
                ("Tokyo Station", "Tokyo Ramen Street in the station basement: several well-known shops under one roof, good on a travel day."),
                ("Ikebukuro / Toshima", "Home to some of the most famous queues; go right at opening time."),
            ],
            "ko": [
                ("신주쿠", "지도에서 가게가 가장 많이 모인 곳. 츠케멘, 니보시, 심야 라멘이 몇 블록 안에 있습니다."),
                ("도쿄역", "역 지하의 '도쿄 라멘 스트리트'에 유명 가게가 모여 있어 이동하는 날 들르기 좋습니다."),
                ("이케부쿠로·도시마", "줄이 긴 유명 가게가 많은 곳. 오픈 시간에 맞춰 가는 것이 좋습니다."),
            ],
        },
        "guides": ["tokyo_ramen_day_course", "tokyo_ramen_street", "Michelin_ramen_tokyo", "tsukemen_art"],
    },
    "hokkaido": {
        "name": {"en": "Hokkaido", "ko": "홋카이도"},
        "title": {
            "en": "Hokkaido Ramen Guide: Sapporo Miso, Asahikawa Shoyu, Hakodate Shio",
            "ko": "홋카이도 라멘 가이드: 삿포로 미소·아사히카와 쇼유·하코다테 시오",
        },
        "description": {
            "en": "Hokkaido ramen shops on OKRamen by city and style — Sapporo miso, Asahikawa shoyu and Hakodate shio — with travel times and what to order.",
            "ko": "OKRamen에 소개한 홋카이도 라멘 가게를 도시와 스타일별로 정리했습니다. 삿포로 미소, 아사히카와 쇼유, 하코다테 시오의 차이와 이동 시간, 주문 요령까지 안내합니다.",
        },
        "intro": {
            "en": [
                "Hokkaido gives you three classic styles in one trip. Sapporo is the home of miso ramen: a rich miso broth, thick wavy noodles, and vegetables stir-fried in the wok, often under a layer of lard that keeps the soup hot in winter.",
                "Asahikawa, about 90 minutes from Sapporo by limited express, is known for shoyu ramen made with a double soup (pork or chicken plus seafood) and a thin film of oil on top. Hakodate, in the far south, goes the other way with a clear, light shio (salt) broth and straight noodles.",
                "If you only have time for one city, Sapporo has the most choice, including the Ramen Yokocho alley in Susukino. New Chitose Airport also has a ramen floor with shops from around Hokkaido — useful before an evening flight.",
            ],
            "ko": [
                "홋카이도에서는 한 번의 여행으로 세 가지 대표 스타일을 맛볼 수 있습니다. 삿포로는 미소 라멘의 본고장입니다. 진한 된장 국물에 굵은 꼬불면, 웍에 볶은 채소를 올리고, 겨울에도 국물이 식지 않도록 위에 라드 기름층을 덮는 경우가 많습니다.",
                "삿포로에서 특급열차로 약 1시간 30분 거리의 아사히카와는 돼지·닭과 해산물을 함께 쓰는 '더블 수프'와 얇은 기름막이 특징인 쇼유 라멘으로 유명합니다. 남쪽 끝의 하코다테는 반대로 맑고 가벼운 시오(소금) 국물에 곧은 면을 씁니다.",
                "한 도시만 갈 수 있다면 선택지가 가장 많은 삿포로가 좋습니다. 스스키노의 '라멘 요코초' 골목도 있습니다. 신치토세 공항에도 홋카이도 각지의 가게가 모인 라멘 코너가 있어 저녁 비행기 전에 들르기 좋습니다.",
            ],
        },
        "tips": {
            "en": [
                ("Sapporo", "Miso ramen and the widest choice; Susukino is busiest late at night."),
                ("Asahikawa", "Shoyu with a seafood-and-pork double soup; easy day trip from Sapporo."),
                ("Hakodate", "Light, clear shio — a good contrast after Sapporo's heavier bowls."),
            ],
            "ko": [
                ("삿포로", "미소 라멘과 가장 많은 선택지. 스스키노는 밤늦게 가장 붐빕니다."),
                ("아사히카와", "해산물과 돼지뼈의 더블 수프 쇼유. 삿포로에서 당일치기로 다녀오기 좋습니다."),
                ("하코다테", "맑고 가벼운 시오. 삿포로의 진한 라멘 뒤에 먹기 좋은 대비입니다."),
            ],
        },
        "guides": ["sapporo_miso_legend", "hokkaido_miso_ramen_course", "asahikawa_oily_layer", "hakodate_clear_shio"],
    },
    "fukuoka": {
        "name": {"en": "Fukuoka", "ko": "후쿠오카"},
        "title": {
            "en": "Fukuoka Ramen Guide: Hakata Tonkotsu, Kurume and Kaedama",
            "ko": "후쿠오카 라멘 가이드: 하카타 돈코츠·구루메·카에다마",
        },
        "description": {
            "en": "Fukuoka ramen shops on OKRamen — Hakata tonkotsu, Kurume and Kitakyushu — with noodle firmness terms, kaedama refills and yatai tips.",
            "ko": "OKRamen에 소개한 후쿠오카 라멘 가게(하카타 돈코츠, 구루메, 기타큐슈)를 정리하고 면 익힘 주문법, 카에다마(면 추가), 야타이 이용 요령을 안내합니다.",
        },
        "intro": {
            "en": [
                "Fukuoka is tonkotsu country. Hakata ramen is a creamy pork-bone broth with very thin, straight noodles that cook in seconds — which is why you order the firmness (barikata, katamen, futsu) and ask for a kaedama, an extra serving of noodles, instead of a bigger bowl.",
                "Kurume, about 20 minutes south of Hakata by shinkansen, is often called the birthplace of tonkotsu ramen, and its bowls tend to be heavier and more pungent than Hakata's. Kitakyushu in the north of the prefecture has its own shops worth a stop if you are travelling on from Honshu.",
                "In the evening, the yatai (street stalls) along the river in Nakasu and around Tenjin serve ramen alongside small dishes. They are fun but cash-only in many cases and can be pricier than a regular shop.",
            ],
            "ko": [
                "후쿠오카는 돈코츠의 고장입니다. 하카타 라멘은 뽀얀 돼지뼈 국물에 몇 초면 익는 아주 가는 직면을 씁니다. 그래서 면의 익힘 정도(바리카타, 카타멘, 후츠)를 골라 주문하고, 곱빼기 대신 '카에다마(면 추가)'를 시키는 것이 일반적입니다.",
                "하카타에서 신칸센으로 약 20분 거리의 구루메는 돈코츠 라멘의 발상지로 자주 소개되며, 하카타보다 진하고 냄새가 강한 편입니다. 현 북쪽의 기타큐슈에도 혼슈에서 넘어올 때 들를 만한 가게가 있습니다.",
                "저녁에는 나카스 강변과 텐진 주변의 야타이(포장마차)에서 라멘과 안주를 함께 즐길 수 있습니다. 분위기는 좋지만 현금만 받는 곳이 많고, 일반 가게보다 비쌀 수 있습니다.",
            ],
        },
        "tips": {
            "en": [
                ("Hakata / Tenjin", "Most shops on the map; easy to try two different tonkotsu bowls in one evening."),
                ("Kurume", "Heavier, old-school tonkotsu; a short shinkansen hop from Hakata."),
                ("Ordering", "Say the firmness when you order, and keep half your soup for a kaedama."),
            ],
            "ko": [
                ("하카타·텐진", "지도에서 가게가 가장 많은 곳. 하룻저녁에 돈코츠 두 그릇을 비교해 보기 좋습니다."),
                ("구루메", "더 진한 옛날식 돈코츠. 하카타에서 신칸센으로 금방입니다."),
                ("주문 요령", "주문할 때 면 익힘을 말하고, 카에다마를 위해 국물을 반쯤 남겨 두세요."),
            ],
        },
        "guides": ["hakata_thin_noodles", "tonkotsu_intensity", "ramen_noodle_firmness", "late_night_culture"],
    },
    "kyoto": {
        "name": {"en": "Kyoto", "ko": "교토"},
        "title": {
            "en": "Kyoto Ramen Guide: Rich Kotteri, Back-Fat Shoyu and Where to Go",
            "ko": "교토 라멘 가이드: 진한 '곳테리'와 세아부라 쇼유",
        },
        "description": {
            "en": "Kyoto ramen shops on OKRamen — rich kotteri chicken broth, back-fat shoyu near Kyoto Station, and heavy tonkotsu — with tips for fitting ramen into a temple day.",
            "ko": "OKRamen에 소개한 교토 라멘 가게를 정리했습니다. 걸쭉한 닭 육수의 '곳테리', 교토역 근처의 세아부라 쇼유, 진한 돈코츠까지, 관광 일정에 라멘을 넣는 요령도 함께 안내합니다.",
        },
        "intro": {
            "en": [
                "Kyoto's food image is delicate, but its ramen is famously heavy. The city is known for kotteri ramen, a thick, almost gravy-like chicken broth, and for dark shoyu ramen topped with pork back fat (seabura) and plenty of green onion.",
                "Two areas matter most for a visitor. Around Kyoto Station, a pair of long-running shops on the east side draw queues from early morning to late at night. In the north-east, the Ichijoji area is known locally as a ramen battleground, with many rich-broth shops along one street.",
                "Kyoto days are long on foot, so ramen works well as a late lunch or a dinner after the temples close. Many shops open late, which helps when restaurants elsewhere are already shut.",
            ],
            "ko": [
                "교토 음식은 담백하다는 이미지가 있지만, 라멘은 진하기로 유명합니다. 걸쭉한 닭 육수의 '곳테리(こってり)' 라멘, 돼지 등지방(세아부라)과 파를 듬뿍 올린 진한 간장 라멘이 교토의 대표 스타일입니다.",
                "여행자에게 중요한 곳은 두 곳입니다. 교토역 동쪽에는 아침부터 밤늦게까지 줄이 서는 오래된 가게 두 곳이 나란히 있습니다. 북동쪽의 이치조지 일대는 진한 국물의 가게가 한 길에 늘어선 '라멘 격전지'로 알려져 있습니다.",
                "교토 관광은 걷는 시간이 길어서, 라멘은 늦은 점심이나 절이 문을 닫은 뒤의 저녁으로 잘 맞습니다. 늦게까지 여는 가게가 많아 다른 식당이 닫은 시간에도 든든합니다.",
            ],
        },
        "tips": {
            "en": [
                ("Kyoto Station", "Back-fat shoyu classics a few minutes' walk east of the station; good before or after a train."),
                ("Ichijoji", "A street of rich-broth shops in the north-east; combine with a visit to the Shugakuin or Shisendo area."),
                ("Pacing", "Kotteri bowls are filling — share sides rather than ordering a rice set the first time."),
            ],
            "ko": [
                ("교토역", "역에서 동쪽으로 몇 분 걸으면 세아부라 쇼유의 노포가 있습니다. 기차 타기 전후에 좋습니다."),
                ("이치조지", "북동쪽의 진한 국물 라멘 거리. 슈가쿠인이나 시센도 쪽 관광과 묶기 좋습니다."),
                ("양 조절", "곳테리는 배가 금방 부릅니다. 처음에는 밥 세트보다 사이드를 나눠 먹는 것을 추천합니다."),
            ],
        },
        "guides": ["kyoto_ramen_culture", "osaka_kyoto_ramen_weekend", "ramen_broth_concentration", "tori_paitan_craze"],
    },
    "osaka": {
        "name": {"en": "Osaka", "ko": "오사카"},
        "title": {
            "en": "Osaka Ramen Guide: Where to Eat Between Namba, Umeda and Kyoto",
            "ko": "오사카 라멘 가이드: 난바·우메다에서 먹을 곳과 교토 연계",
        },
        "description": {
            "en": "Osaka ramen shops on OKRamen by style, plus how to pair Osaka and Kyoto on a ramen weekend. Tips for Namba, Umeda and late-night bowls.",
            "ko": "OKRamen에 소개한 오사카 라멘 가게를 스타일별로 정리하고, 오사카와 교토를 묶는 라멘 주말 코스, 난바·우메다·심야 라멘 요령을 안내합니다.",
        },
        "intro": {
            "en": [
                "Osaka is better known for okonomiyaki and takoyaki than for one ramen style, and that works in your favour: the city has a wide mix — creamy chicken paitan, light shio, niboshi (dried sardine) and tonkotsu — without the extreme queues of Tokyo's famous shops.",
                "Most visitors base themselves in Namba or Umeda, and both have good options within walking distance. Kyoto is a short train ride away, so a ramen weekend that pairs Osaka's newer shops with Kyoto's heavy classics is easy to plan.",
                "Osaka eats late. If you are out in Dotonbori or Shinsaibashi, you will find ramen counters open well after other restaurants have closed.",
            ],
            "ko": [
                "오사카는 하나의 라멘 스타일보다 오코노미야키와 다코야키로 더 유명합니다. 그게 오히려 장점입니다. 크리미한 닭 파이탄, 가벼운 시오, 니보시(멸치), 돈코츠까지 다양한 가게가 있으면서도 도쿄 유명 가게처럼 극단적인 줄은 드뭅니다.",
                "여행자는 대부분 난바나 우메다에 묵는데, 두 곳 모두 걸어서 갈 수 있는 가게가 있습니다. 교토까지 전철로 금방이라, 오사카의 새로운 가게와 교토의 진한 노포를 묶는 라멘 주말 코스도 쉽게 짤 수 있습니다.",
                "오사카는 밤이 깁니다. 도톤보리나 신사이바시에서는 다른 식당이 문을 닫은 뒤에도 늦게까지 여는 라멘 가게를 찾을 수 있습니다.",
            ],
        },
        "tips": {
            "en": [
                ("Namba / Dotonbori", "Late-night bowls close to the main sightseeing strip."),
                ("Umeda", "Convenient on arrival and departure days around Osaka Station."),
                ("With Kyoto", "Pair light Osaka bowls with Kyoto's rich kotteri on the same weekend."),
            ],
            "ko": [
                ("난바·도톤보리", "관광 중심가 바로 옆에서 늦게까지 먹을 수 있습니다."),
                ("우메다", "오사카역 주변이라 도착·출발하는 날에 편합니다."),
                ("교토와 함께", "가벼운 오사카 라멘과 교토의 진한 곳테리를 한 주말에 비교해 보세요."),
            ],
        },
        "guides": ["osaka_kyoto_ramen_weekend", "kyoto_ramen_culture", "late_night_culture", "solo_traveler_ramen"],
    },
}

OTHER_LABEL = {"en": "Other regions", "ko": "그 밖의 지역"}


# Korean content files use Korean category names.
CATEGORY_ALIASES = {
    "돈코츠": "Tonkotsu",
    "쇼유": "Shoyu",
    "미소": "Miso",
    "시오": "Shio",
    "츠케멘": "Tsukemen",
    "치킨라멘": "Chicken",
    "치킨 라멘": "Chicken",
    "프리미엄": "Premium",
    "심야영업": "Late Night",
    "비건": "Vegan",
    "혼밥성지": "Solo Friendly",
    "현지인맛집": "Local Gem",
}


def canonical_category(cat: str) -> str:
    cat = str(cat or "").strip()
    return CATEGORY_ALIASES.get(cat, cat)


def label(key: str, lang: str) -> str:
    return STYLE_LABELS.get(key, {}).get(lang) or key


def shop_rows(ramens: list[dict], lang: str) -> list[dict]:
    """Shops for one language, with area and display name, sorted by area then name."""
    rows = []
    for r in ramens:
        if r.get("lang") != lang or not r.get("link"):
            continue
        cats = [canonical_category(c) for c in (r.get("categories") or []) if c]
        area = area_for(r.get("lat"), r.get("lng"))
        rows.append({
            "id": r["id"],
            "link": r["link"],
            "name": slug_to_shop_name(r["id"]),
            "address": str(r.get("address") or ""),
            "area": area,
            "area_name": (AREAS[area]["name"][lang] if area in AREAS else OTHER_LABEL[lang]),
            "styles": [c for c in cats if c in STYLE_KEYS],
            "features": [c for c in cats if c in FEATURE_KEYS],
            "summary": str(r.get("summary") or ""),
            "thumbnail": r.get("thumbnail") or "",
        })
    order = {a: i for i, a in enumerate(AREA_ORDER + ["other"])}
    rows.sort(key=lambda x: (order.get(x["area"], 99), x["name"].lower()))
    return rows


def area_counts(rows: list[dict]) -> dict[str, int]:
    out: dict[str, int] = {}
    for r in rows:
        out[r["area"]] = out.get(r["area"], 0) + 1
    return out


def group_by_style(rows: list[dict]) -> list[tuple[str, list[dict]]]:
    """Group shops under their first style; shops with no style go last."""
    groups: dict[str, list[dict]] = {}
    for r in rows:
        key = r["styles"][0] if r["styles"] else "Local Gem"
        groups.setdefault(key, []).append(r)
    order = STYLE_KEYS + ["Local Gem"]
    return [(k, groups[k]) for k in order if k in groups]
