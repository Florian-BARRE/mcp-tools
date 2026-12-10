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


def test_a_numbered_list_keeps_its_start_and_goes_on_after_a_blank_line():
    body = RENDER.render("3. un\n   - a\n4. deux\n\n5. trois")
    assert 'start="3"' in body.html and body.html.count("<ol") == 1
    assert body.text == "3. un\n   - a\n4. deux\n5. trois"


def test_a_sub_item_after_a_blank_line_stays_under_its_item():
    body = RENDER.render("- Préparer\n\n  - Relire\n\n- Envoyer\n\nMerci")
    assert body.html.count("<ul ") == 2 and "<li>Préparer<ul " in body.html
    assert body.text == "- Préparer\n   - Relire\n- Envoyer\n\nMerci"


def test_code_under_a_step_keeps_the_numbering():
    body = RENDER.render("1. Déployer\n   ```sh\n   npm run build\n   ```\n1. Vérifier")
    assert body.html.count("<ol ") == 1 and "npm&nbsp;run&nbsp;build</td>" in body.html
    assert body.text == "1. Déployer\n   npm run build\n2. Vérifier"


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


def test_nothing_applies_inside_an_address_and_no_link_holds_another():
    body = RENDER.render("[a](https://example.com/`v`) [<https://x.example>](https://example.org)")
    assert 'href="https://example.com/<' not in body.html
    assert body.html.count("<a ") == body.html.count("</a>")
    assert body.html.count("<a ") == 2 and 'href="https://example.org"' in body.html
    assert 'href="https://x.example"' not in body.html
    stars = RENDER.render("[b](https://example.com/*a*)")
    assert 'href="https://example.com/*a*"' in stars.html and "<em>" not in stars.html


def test_a_very_deep_list_is_flattened_not_a_crash():
    body = RENDER.render("\n".join(" " * depth + "- x" for depth in range(1100)))
    assert body.html.count("<li>") == 1100 and body.html.count("<ul ") == 6


def test_only_a_fence_alone_closes_code_and_its_blank_lines_stay():
    body = RENDER.render("~~~\n\nfirst\n~~~ not the end\n~~~")
    assert "not&nbsp;the&nbsp;end" in body.html
    assert body.text == "\nfirst\n~~~ not the end"


def test_a_line_after_a_sub_list_belongs_to_its_parent():
    body = RENDER.render("- Parent\n  - Child\n  Closing")
    assert "<li>Child</li></ul>Closing</li>" in body.html
    assert body.text == "- Parent\n   - Child\n   Closing"


def test_a_table_needs_a_separator_of_its_width_and_stops_at_another_block():
    assert "<table" not in RENDER.render("A | B\n|---|").html
    body = RENDER.render("A | B\n--|--\n> Alice | Sales")
    assert body.html.count("<tr>") == 2 and "border-left" in body.html
    assert "`<br>`" not in body.text
    assert RENDER.render("| A |\n|---|\n| `<br>` |").text == "A\n<br>"


def test_pasted_plain_text_keeps_its_signs():
    body = "+ 33 1 23\n___\n>> prior\n\nC:\\work\\_old \\\\server\\share"
    assert RENDER.render(body).text == (
        "+ 33 1 23\n___\n> > prior\n\nC:\\work\\_old \\\\server\\share"
    )


def test_an_address_keeps_its_parentheses_and_backticks():
    url = "https://en.wikipedia.org/wiki/Mercury_(planet)"
    body = RENDER.render(
        f"[Mercury]({url}) [Report](https://example.com/`v`) `[a](https://x.example)`"
    )
    assert f'href="{url}"' in body.html and 'href="https://example.com/`v`"' in body.html
    assert body.html.count("<a ") == 2
    assert body.text == (f"Mercury ({url}) Report (https://example.com/`v`) [a](https://x.example)")


def test_an_indented_fence_inside_code_is_content():
    body = RENDER.render("```markdown\n    ```\n    example\n    ```\n```\nThanks")
    assert body.text == "    ```\n    example\n    ```\nThanks"


def test_a_dash_cell_and_an_escaped_pipe_stay_in_the_table():
    body = RENDER.render("Amount | Status\n--- | ---\n- | Pending\n10 | Paid")
    assert body.html.count("<tr>") == 3 and "<ul" not in body.html
    command = RENDER.render("| Command |\n|---|\n| `cat file \\| sort` |")
    assert command.text == "Command\ncat file | sort" and "\\" not in command.html


def test_a_short_row_with_a_dash_a_plus_bullet_and_bold_across_a_cell_break():
    table = RENDER.render("A | B | C\n--|--|--\n- | En attente\nF | P | OK")
    assert table.html.count("<tr>") == 3 and "<ul" not in table.html
    assert RENDER.render("+ un\n+ 10 postes").html.count("<li>") == 2
    assert "<li>" not in RENDER.render("+ 33 6 12 34 56 78").html
    cell = RENDER.render("| Agences |\n|---|\n| **Paris<br>Lyon** |")
    assert "<strong>Paris<br>Lyon</strong>" in cell.html and cell.text == "Agences\nParis Lyon"
