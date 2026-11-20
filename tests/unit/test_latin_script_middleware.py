import json
import re

import pytest
from django.http import HttpResponse, StreamingHttpResponse
from django.utils import translation

pytestmark = pytest.mark.unit

HTML = "text/html; charset=utf-8"


def _html(body: str, content_type: str = HTML) -> HttpResponse:
    return HttpResponse(body, content_type=content_type)


def _run(run_middleware, response, lang="sr-latn"):
    # The middleware keys on the URL language prefix, so the path follows the language.
    with translation.override(lang):
        return run_middleware(response, path=f"/{lang}/")


def test_middleware_sr_latn_text_node_transliterated(run_middleware):
    out = _run(run_middleware, _html("<html><body><p>Руђер Бошковић</p></body></html>"))
    assert "<p>Ruđer Bošković</p>" in out.content.decode()


@pytest.mark.parametrize("attr", ["title", "alt", "aria-label", "placeholder"])
def test_middleware_sr_latn_text_attributes_transliterated(run_middleware, attr):
    out = _run(run_middleware, _html(f'<p><span {attr}="Љубав">x</span></p>'))
    assert f'{attr}="Ljubav"' in out.content.decode()


def test_middleware_sr_latn_meta_description_content_transliterated(run_middleware):
    html = '<head><meta name="description" content="Опис друштва"></head>'
    out = _run(run_middleware, _html(html))
    assert 'content="Opis društva"' in out.content.decode()


def test_middleware_sr_latn_og_meta_content_transliterated(run_middleware):
    html = (
        '<head><meta property="og:title" content="Џеп">'
        '<meta property="og:description" content="Шума"></head>'
    )
    body = _run(run_middleware, _html(html)).content.decode()
    assert 'content="Džep"' in body
    assert 'content="Šuma"' in body


def test_middleware_sr_latn_href_and_src_untouched(run_middleware):
    html = '<a href="/вести/" data-x="Вести">Вести</a><img src="/слика.png" alt="Слика">'
    body = _run(run_middleware, _html(html)).content.decode()
    assert 'href="/вести/"' in body
    assert 'src="/слика.png"' in body
    assert 'data-x="Вести"' in body
    assert ">Vesti</a>" in body
    assert 'alt="Slika"' in body


def test_middleware_sr_latn_other_meta_content_untouched(run_middleware):
    html = '<head><meta name="author" content="Аутор"></head>'
    assert 'content="Аутор"' in _run(run_middleware, _html(html)).content.decode()


def test_middleware_sr_latn_tag_and_attribute_names_untouched(run_middleware):
    html = '<div class="card" id="main"><p>Текст</p></div>'
    body = _run(run_middleware, _html(html)).content.decode()
    assert '<div class="card" id="main">' in body
    assert "<p>Tekst</p>" in body


@pytest.mark.parametrize("tag", ["script", "style", "pre", "code", "textarea"])
def test_middleware_sr_latn_raw_text_elements_untouched(run_middleware, tag):
    html = f"<body><{tag}>Руђер</{tag}><p>Руђер</p></body>"
    body = _run(run_middleware, _html(html)).content.decode()
    assert f"<{tag}>Руђер</{tag}>" in body
    assert "<p>Ruđer</p>" in body


def test_middleware_sr_latn_ld_json_script_transliterated_and_valid_json(run_middleware):
    payload = {"@type": "Organization", "name": "Руђер Бошковић", "tags": ["Љубав"]}
    html = (
        '<head><script type="application/ld+json">'
        + json.dumps(payload, ensure_ascii=False)
        + "</script></head>"
    )
    body = _run(run_middleware, _html(html)).content.decode()
    match = re.search(r'<script type="application/ld\+json">(.*?)</script>', body, re.S)
    assert match
    assert json.loads(match.group(1)) == {
        "@type": "Organization",
        "name": "Ruđer Bošković",
        "tags": ["Ljubav"],
    }
    assert not re.search(r"[Ѐ-ӿ]", body)


def test_middleware_sr_latn_plain_script_with_cyrillic_untouched(run_middleware):
    html = (
        '<body><script>var s = "Руђер";</script>'
        '<script type="text/javascript">x="Љ"</script></body>'
    )
    body = _run(run_middleware, _html(html)).content.decode()
    assert '<script>var s = "Руђер";</script>' in body
    assert '<script type="text/javascript">x="Љ"</script>' in body


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_middleware_non_latin_language_ld_json_unchanged(run_middleware, lang):
    html = '<script type="application/ld+json">{"name": "Руђер"}</script>'
    assert _run(run_middleware, _html(html), lang=lang).content.decode() == html


def test_middleware_sr_latn_entities_preserved(run_middleware):
    body = _run(run_middleware, _html("<p>Земља &amp; Месец &lt;3</p>")).content.decode()
    assert "Zemlja &amp; Mesec &lt;3" in body


def test_middleware_sr_latn_json_response_untouched(run_middleware):
    raw = '{"name": "Руђер"}'
    out = _run(run_middleware, _html(raw, content_type="application/json"))
    assert out.content.decode() == raw


def test_middleware_sr_latn_streaming_response_untouched(run_middleware):
    resp = StreamingHttpResponse(iter(["<p>Руђер</p>".encode()]), content_type=HTML)
    out = _run(run_middleware, resp)
    assert b"".join(out.streaming_content).decode() == "<p>Руђер</p>"


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_middleware_non_latin_language_html_unchanged(run_middleware, lang):
    html = "<p title='Љ'>Руђер</p>"
    out = _run(run_middleware, _html(html), lang=lang)
    assert out.content.decode() == html


def test_middleware_sr_latn_content_length_matches_body(run_middleware):
    response = _html("<p>Љубав њутн џеп</p>")
    response["Content-Length"] = str(len(response.content))
    out = _run(run_middleware, response)
    assert int(out["Content-Length"]) == len(out.content)
    assert "Ljubav njutn džep" in out.content.decode()


def test_middleware_sr_latn_og_site_name_transliterated(run_middleware):
    html = '<head><meta property="og:site_name" content="Друштво"></head>'
    assert 'content="Društvo"' in _run(run_middleware, _html(html)).content.decode()


@pytest.mark.parametrize("prop", ["og:url", "og:image"])
def test_middleware_sr_latn_og_url_and_image_untouched(run_middleware, prop):
    html = f'<head><meta property="{prop}" content="https://x.rs/слика/руђер.png"></head>'
    body = _run(run_middleware, _html(html)).content.decode()
    assert 'content="https://x.rs/слика/руђер.png"' in body


@pytest.mark.parametrize(
    ("path", "accept_language"),
    [("/admin/login/", "sr-Latn"), ("/health", "sr-Latn"), ("/en/", "sr-Latn")],
    ids=["admin-login", "health", "en-prefix"],
)
def test_middleware_non_sr_latn_prefix_untouched_despite_accept_language(
    run_middleware, rf, path, accept_language
):
    from apps.core.middleware import LatinScriptMiddleware

    html = "<p>Руђер</p>"
    request = rf.get(path, headers={"accept-language": accept_language})
    out = LatinScriptMiddleware(lambda r: _html(html))(request)
    assert out.content.decode() == html


# Security vectors: transliteration must never create active markup.


def test_html_to_latin_cyrillic_tag_lookalike_does_not_produce_script():
    from apps.core.middleware import html_to_latin

    out = html_to_latin("<p><сцрипт>алерт(1)</сцрипт></p>")
    assert "<script" not in out.lower()
    assert "&lt;" in out


def test_html_to_latin_cyrillic_attribute_lookalike_does_not_produce_onerror():
    from apps.core.middleware import html_to_latin

    out = html_to_latin('<img src=x b"c оnеррор=алерт(1)>')
    # The lone "<" becomes text, so no real <img> tag (and no live onerror attribute) exists.
    assert "<img" not in out.lower()


def test_html_to_latin_cyrillic_entity_lookalike_does_not_become_real_entity():
    from apps.core.middleware import html_to_latin

    out = html_to_latin("&лт;б&гт;")
    assert "&lt;b&gt;" not in out
    assert "&amp;" in out


def test_html_to_latin_ld_json_script_breakout_is_escaped_and_valid_json():
    from apps.core.middleware import html_to_latin

    payload = '{"n":"</сцрипт><сцрипт>алерт(1)</сцрипт>"}'
    out = html_to_latin(f'<script type="application/ld+json">{payload}</script>')
    inner = re.search(r'<script type="application/ld\+json">(.*)</script>$', out, re.S).group(1)
    assert "</script" not in inner.lower()
    assert "<script" not in inner.lower()
    assert json.loads(inner)["n"].lower().count("script") == 3
