# ====== Code Summary ======
# DraftLayout: the HTML document carries the style, the content, the signature then the quote; the
# text body puts « -- » before the signature, then the quote.

# ====== Third-Party Library Imports ======
from imap_mail.libs.drafts import DraftLayout, DraftStyle, RenderedBody


def test_the_document_holds_the_pieces_in_order_with_the_style():
    layout = DraftLayout(DraftStyle())
    bodies = layout.lay_out(
        RenderedBody("<p>corps</p>", "corps"),
        RenderedBody("<b>Prénom Nom</b>", "Prénom Nom"),
        RenderedBody("<blockquote>avant</blockquote>", "> avant"),
    )
    html = bodies.html
    assert html.startswith("<!DOCTYPE html>")
    assert "font-family:Arial, Helvetica, sans-serif;font-size:14px" in html
    assert "color:" not in html and 'width="100%"' in html and "max-width:680px" in html
    assert html.index("corps") < html.index("Prénom Nom") < html.index("avant")
    assert bodies.text == "corps\n\n-- \nPrénom Nom\n\n> avant\n"


def test_without_signature_nor_quote():
    bodies = DraftLayout(DraftStyle(font_size_px=16)).lay_out(
        RenderedBody("<p>x</p>", "x"), None, None
    )
    assert "font-size:16px" in bodies.html and "$" not in bodies.html
    assert bodies.text == "x\n"
