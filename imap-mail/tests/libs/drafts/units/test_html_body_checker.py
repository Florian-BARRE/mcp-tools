# ====== Code Summary ======
# HtmlBodyChecker: ordinary mail HTML with cid: images passes and is rebuilt escaped; anything
# outside the allowlists is refused, including encoded attribute values (entities decoded as a
# browser does), CSS functions and escapes, elements that load a resource, comments and
# declarations, images without width and height, and flex or grid layouts.

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.libs.drafts import HtmlBodyChecker


@pytest.mark.parametrize(
    "fragment",
    [
        "<p>Bonjour</p>",
        '<table style="border:1px solid #ccc"><tr><td>a</td></tr></table>',
        '<img src="cid:logo.png" width="120" height="40" alt="logo">',
        '<a href="https://example.com">site</a>',
        '<a href="mailto:someone@example.com">mail</a>',
        "<p style=\"font-family:'Segoe UI', Arial;font-size:14px;"
        'mso-line-height-rule:exactly">x</p>',
        '<td align="center" valign="top" width="50%" bgcolor="#ffffff">x</td>',
        "<br/><hr>",
    ],
)
def test_ordinary_html_passes(fragment):
    assert HtmlBodyChecker.is_allowed(fragment)


@pytest.mark.parametrize(
    "fragment",
    [
        "<script>alert(1)</script>",
        "<SCRIPT src=x></SCRIPT>",
        '<iframe src="https://x.example"></iframe>',
        "<form action=x><input></form>",
        '<meta http-equiv="refresh" content="0;url=x">',
        '<link rel="stylesheet" href="https://x.example/a.css">',
        '<video src="https://x.example/v.mp4"></video>',
        '<audio src="https://x.example/a.mp3"></audio>',
        '<object data="https://x.example/o"></object>',
        '<input type="image" src="https://x.example/i.png">',
        '<table background="https://x.example/b.png"><tr><td>x</td></tr></table>',
        '<p onclick="steal()">x</p>',
        "<img src=x onerror=alert(1)>",
        '<a href="javascript:alert(1)">x</a>',
        '<a href="JaVaScRiPt :x">x</a>',
        '<a href="&#106;avascript:alert(1)">x</a>',
        '<a href="java&#x09;script:alert(1)">x</a>',
        '<a href=" https://example.com">x</a>',
        '<a href="data:text/html,x">x</a>',
        '<img src="https://tracker.example/p.gif" width="1" height="1">',
        '<img src="&#x68;ttps://tracker.example/p.gif" width="1" height="1">',
        "<img alt=x>",
        '<img src="cid:a.png" width="1" height="1" srcset="https://x.example/a.png 2x">',
        '<td background="https://x.example/b.png">x</td>',
        '<div style="background:url(https://x.example/b.png)">x</div>',
        '<div style="background-image:url(cid:a.png)">x</div>',
        '<div style="color:red;width:expression(alert(1))">x</div>',
        '<div style="color:\\72 ed">x</div>',
        '<div style="width:1px/**/">x</div>',
        '<div style="behavior:url(x.htc)">x</div>',
        '<div style="-moz-binding:x">x</div>',
        '<div style="color:var(--x)">x</div>',
        '<div style="font-family:&quot;x&quot;;background:url(https://x.example)">x</div>',
        "<svg><circle/></svg>",
        '<img src="cid:logo.png" alt="no size">',
        '<img src="cid:logo.png" width="120">',
        '<img src="cid:logo.png" width="120" height="40" width="9">',
        "<style>p{color:red}</style><p>x</p>",
        '<div style="display:flex">x</div>',
        '<div style="display: inline-grid">x</div>',
        "<!--[if mso]><v:rect/><![endif]-->",
        "<!DOCTYPE html><p>x</p>",
        '<p class="x">x</p>',
        "<base href=https://x.example/>",
    ],
)
def test_refused_html(fragment):
    assert not HtmlBodyChecker.is_allowed(fragment)


def test_the_rebuilt_fragment_is_escaped():
    rebuilt = HtmlBodyChecker.rebuild(
        '<p title="a &quot;b&quot; &lt;c&gt;">1 &lt; 2 &amp; <b>gras</b></p><img src="cid:a.png" '
        'width=10 height="10"/>'
    )
    assert rebuilt == (
        '<p title="a &quot;b&quot; &lt;c&gt;">1 &lt; 2 &amp; <b>gras</b></p>'
        '<img src="cid:a.png" width="10" height="10">'
    )


def test_an_unfinished_tag_stays_text():
    assert HtmlBodyChecker.rebuild('<p>x</p><img src="https://x.example/p.gif" ') in (
        "<p>x</p>",
        "<p>x</p>&lt;img src=&quot;https://x.example/p.gif&quot; ",
        '<p>x</p>&lt;img src="https://x.example/p.gif" ',
    )
