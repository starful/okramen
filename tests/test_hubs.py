import json
import re

import ramen_hubs


def test_area_for_boxes():
    assert ramen_hubs.area_for(35.69, 139.70) == "tokyo"
    assert ramen_hubs.area_for(43.06, 141.35) == "hokkaido"
    assert ramen_hubs.area_for(33.31, 130.51) == "fukuoka"  # Kurume
    assert ramen_hubs.area_for(34.75, 135.83) == "kyoto"  # Kizugawa
    assert ramen_hubs.area_for(34.67, 135.50) == "osaka"
    assert ramen_hubs.area_for(34.40, 133.20) == "other"
    assert ramen_hubs.area_for(None, "x") == "other"


def test_every_area_has_both_languages():
    for slug, area in ramen_hubs.AREAS.items():
        for key in ("name", "title", "description", "intro", "tips"):
            assert area[key]["en"] and area[key]["ko"], (slug, key)


def test_area_pages_render(client):
    for slug in ramen_hubs.AREA_ORDER:
        for suffix in ("", "?lang=ko"):
            res = client.get(f"/area/{slug}{suffix}")
            assert res.status_code == 200
            html = res.get_data(as_text=True)
            assert f'rel="canonical" href="https://okramen.net/area/{slug}{suffix}"' in html
            ld = re.search(r'ld\+json">(.*?)</script>', html, re.S).group(1)
            data = json.loads(ld.replace("<\\/", "</"))
            assert data["numberOfItems"] == len(data["itemListElement"]) > 0
    assert client.get("/area/nowhere").status_code == 404


def test_finder_lists_shops(client):
    html = client.get("/finder").get_data(as_text=True)
    assert html.count('class="finder-item"') > 50
    assert 'data-area="tokyo"' in html
    ko = client.get("/finder?lang=ko").get_data(as_text=True)
    assert "라멘 찾기" in ko


def test_sitemap_has_hubs(client):
    xml = client.get("/sitemap.xml").get_data(as_text=True)
    assert "https://okramen.net/finder</loc>" in xml
    assert "https://okramen.net/area/tokyo?lang=ko</loc>" in xml


def test_korean_categories_map_to_filters(client):
    ko = client.get("/finder?lang=ko").get_data(as_text=True)
    assert 'data-styles="Tonkotsu' in ko
    assert "돈코츠(돼지뼈)" in ko
    tokyo_ko = client.get("/area/tokyo?lang=ko").get_data(as_text=True)
    assert "쇼유(간장)" in tokyo_ko
