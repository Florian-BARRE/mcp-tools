# ====== Code Summary ======
# LightMarkupRenderer: paragraphs, line breaks, bullet and numbered lists, quotes, bold, italic and
# links rendered to HTML and to a clean text from the same source; anything that looks like HTML
# stays escaped text; a link is only https, http or mailto.

# ====== Third-Party Library Imports ======
from imap_mail.libs.drafts import LightMarkupRenderer

RENDER = LightMarkupRenderer()


def test_paragraphs_and_line_breaks():
    body = RENDER.render("Bonjour Sandy,\n\nVoici le point.\nÀ demain.")
    assert body.html.count("<p ") == 2 and "Voici le point.<br>À demain." in body.html
    assert body.text == "Bonjour Sandy,\n\nVoici le point.\nÀ demain."


def test_lists_quotes_and_inline_marks():
    body = RENDER.render(
        "Points :\n- **devis** signé\n- *planning*\n\n1. un\n2) deux\n\n> cité\n"
        "Voir [le site](https://example.com/a?b=1&c=2)."
    )
    assert "<ul " in body.html and "<li><strong>devis</strong> signé</li>" in body.html
    assert "<li><em>planning</em></li>" in body.html and "<ol " in body.html
    assert "border-left:3px solid #cccccc" in body.html
    assert '<a href="https://example.com/a?b=1&amp;c=2"' in body.html
    assert body.text == (
        "Points :\n- devis signé\n- planning\n\n1. un\n2. deux\n\n> cité\n"
        "Voir le site (https://example.com/a?b=1&c=2)."
    )


def test_html_in_the_body_stays_text():
    body = RENDER.render('<script>alert(1)</script> <img src="https://x.example/p.gif">')
    assert "<script" not in body.html and "&lt;script&gt;" in body.html
    assert "<img" not in body.html


def test_only_safe_links():
    body = RENDER.render("[clic](javascript:alert(1)) [m](mailto:a@example.com)")
    assert 'href="mailto:a@example.com"' in body.html
    assert 'href="javascript' not in body.html


def test_a_star_inside_a_word_is_not_italic():
    assert "<em>" not in RENDER.render("2*3*4 et a * b").html
