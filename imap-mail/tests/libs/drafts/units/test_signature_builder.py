# ====== Code Summary ======
# SignatureBuilder: a neutral example signature with its logo is accepted, its text derived when
# no signature.txt is given; refused HTML, a missing or unused image, a fake image or too many
# images are refused with a fixed reason that quotes nothing.

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.libs.drafts import SignatureBuilder, SignatureError

PNG = b"\x89PNG\r\n\x1a\nlogo"
HTML = (
    "<p><b>Prénom Nom</b><br>Exemple SAS</p>"
    '<img src="cid:logo.png" width="120" height="40" alt="logo">'
)


def test_a_signature_with_its_logo():
    signature = SignatureBuilder().build(HTML, None, [("logo.png", PNG)])
    assert signature.text == "Prénom Nom\nExemple SAS"
    assert [image.name for image in signature.images] == ["logo.png"]


def test_the_given_text_wins():
    assert SignatureBuilder().build("<p>x</p>", "Texte\n", []).text == "Texte"


@pytest.mark.parametrize(
    ("html", "images"),
    [
        ("", []),
        ('<p onclick="x">secret-x1</p>', []),
        ('<img src="https://x.example/l.png">', []),
        (HTML, []),
        ("<p>x</p>", [("logo.png", PNG)]),
        (HTML, [("logo.png", b"not a png secret-x1")]),
        (HTML, [("logo.svg", b"<svg/>")]),
        (
            "<p>x</p>" + "".join(f'<img src="cid:{n}.png" width="1" height="1">' for n in range(6)),
            [(f"{n}.png", PNG) for n in range(6)],
        ),
    ],
)
def test_refused_signatures(html, images):
    with pytest.raises(SignatureError) as caught:
        SignatureBuilder().build(html, None, images)
    assert "secret-x1" not in str(caught.value) and "logo" not in str(caught.value)
