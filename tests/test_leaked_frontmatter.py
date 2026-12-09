from leaked_frontmatter import strip_leaked_frontmatter


def test_strips_leaked_block():
    body = "lang: en\ntitle: Old title\nsummary: Old summary\n  continued\n\n## Real heading\nText"
    assert strip_leaked_frontmatter(body).startswith("## Real heading")


def test_keeps_normal_body():
    body = "## Heading\nlang: en is mentioned here"
    assert strip_leaked_frontmatter(body) == body
    assert strip_leaked_frontmatter("Title: a real sentence.\n\nMore") == "Title: a real sentence.\n\nMore"


def test_no_leak_on_rendered_pages(client):
    for path in ("/guide/hakata_thin_noodles_en", "/guide/types_of_ramen_ko", "/ramen/ichiran_shinjuku_en"):
        html = client.get(path).get_data(as_text=True)
        assert "<p>lang: " not in html, path
