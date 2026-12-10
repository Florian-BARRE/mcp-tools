# ====== Code Summary ======
# The Markdown blocks of a draft body: headings, tables, nested lists, code, rules and the marks
# inside a line, so that no Markdown sign reaches the mail.

# ====== Third-Party Library Imports ======
from imap_mail.libs.drafts import DraftStyle, LightMarkupRenderer

RENDER = LightMarkupRenderer()


def test_headings_are_titles_without_their_signs():
    body = RENDER.render("# Budget 2027 #\n## Détail\nLe point.")
    assert "#" not in body.text and body.text == "Budget 2027\nDétail\nLe point."
    assert "font-size:19px" in body.html and "font-size:17px" in body.html
    assert body.html.count("font-weight:bold") == 2


def test_a_sharp_sign_that_is_not_a_title_stays():
    assert RENDER.render("#12 en C# livré").text == "#12 en C# livré"


def test_a_table_has_bordered_cells_and_keeps_every_cell():
    body = RENDER.render(
        "Voici :\n| Poste | Montant |\n|:---|---:|\n| **Licences** | 4 200 € |\n| A \\| B | 1 | 2 |"
    )
    assert body.html.count("<th ") == 3 and body.html.count("<td ") == 6
    assert 'align="right"' in body.html and "<strong>Licences</strong>" in body.html
    assert "A | B" in body.html and "---" not in body.html
    assert body.text == "Voici :\nPoste | Montant\nLicences | 4 200 €\nA | B | 1 | 2"


def test_a_table_cell_takes_the_mailbox_look_and_line_breaks():
    renderer = LightMarkupRenderer(DraftStyle(font_size_px=16))
    body = renderer.render("a | b\n--|--\nun<br>deux | <b>x</b>")
    assert "font-size:16px" in body.html and "un<br>deux" in body.html
    assert "<b>" not in body.html


def test_pipes_without_a_separator_stay_text():
    body = RENDER.render("oui | non\npeut-être | jamais")
    assert "<table" not in body.html and body.text == "oui | non\npeut-être | jamais"


def test_nested_lists_and_continued_items():
    body = RENDER.render("- un\n  suite\n  - deux\n    - trois\n- quatre")
    assert body.html.count("<ul ") == 3 and body.html.count("</ul>") == 3
    assert "<li>un<br>suite<ul " in body.html
    assert body.text == "- un\n   suite\n   - deux\n      - trois\n- quatre"


def test_a_numbered_list_keeps_its_start_and_its_bullets():
    body = RENDER.render("1. un\n   - a\n2. deux\n\n3. trois")
    assert 'start="3"' in body.html and body.html.count("<ol") == 2
    assert body.text == "1. un\n   - a\n2. deux\n\n3. trois"


def test_code_is_shown_as_written():
    body = RENDER.render("Lance `ls *a*` :\n\n```bash\n# **pas un titre**\n  <ok>\n```")
    assert "<em>" not in body.html and "<strong>" not in body.html
    assert "&nbsp;&nbsp;&lt;ok&gt;" in body.html and "`" not in body.html
    assert body.text == "Lance ls *a* :\n\n# **pas un titre**\n  <ok>"


def test_rules_struck_text_escapes_and_links():
    body = RENDER.render(
        "~~vieux~~ \\*brut\\*\n\n---\n\n![schéma](https://example.com/s.png) <https://example.com>"
    )
    assert "<s>vieux</s>" in body.html and "*brut*" in body.html and "<em>" not in body.html
    assert "border-top:1px solid" in body.html and "<img" not in body.html
    assert body.html.count("<a href=") == 2
    assert body.text == (
        "vieux *brut*\n\n----------\n\nschéma (https://example.com/s.png) https://example.com"
    )


def test_a_null_character_never_breaks_the_rendering():
    assert RENDER.render("a\x000\x00b").text == "a0b"
