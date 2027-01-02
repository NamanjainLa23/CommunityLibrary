"""HTML for notification emails. Tables and inline styles, because mail apps ignore most CSS."""
from html import escape

FONT = "-apple-system,'Segoe UI',Helvetica,Arial,sans-serif"
SERIF = "Georgia,'Palatino Linotype',serif"


def _book_card(book: dict) -> str:
    cover = book.get("cover") or ""
    if cover.startswith("https://"):
        picture = (f'<img src="{escape(cover)}" width="80" alt="Book cover" '
                   'style="display:block;width:80px;border-radius:6px">')
    else:
        picture = ('<div style="width:80px;height:112px;line-height:112px;text-align:center;'
                   'font-size:36px;background:#ffc145;border-radius:6px">&#128214;</div>')
    author = book.get("author")
    author_line = "" if not author or author == "Unknown author" else (
        f'<div style="font-size:14px;color:#615172;padding-top:2px">by {escape(author)}</div>')
    return f"""
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:20px 0;background:#fff4e6;border:1px solid #efdcea;border-radius:12px">
<tr>
<td width="80" valign="top" style="padding:16px">{picture}</td>
<td valign="top" style="padding:16px 16px 16px 0">
<div style="font-family:{SERIF};font-size:19px;line-height:1.3;color:#2b1d3a">{escape(book["title"])}</div>
{author_line}
<div style="font-size:13px;color:#615172;padding-top:12px">ISBN&nbsp; <b style="color:#2b1d3a">{escape(book.get("isbn") or "Not available")}</b></div>
<div style="font-size:13px;color:#615172;padding-top:4px">Date&nbsp; <b style="color:#2b1d3a">{escape(book["date"])}</b></div>
</td>
</tr>
</table>"""


def render_email(headline: str, body: str, url: str, logo_url: str, book: dict = None) -> str:
    card = _book_card(book) if book else ""
    stripes = "".join(
        f'<td height="6" bgcolor="{c}" style="font-size:0;line-height:0">&nbsp;</td>'
        for c in ("#ff6b5e", "#ffc145", "#2ec4a6", "#be185d"))
    return f"""<!doctype html>
<html><body style="margin:0;padding:0;background:#fff4e6">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="#fff4e6">
<tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:520px;background:#ffffff;border-radius:16px;overflow:hidden;font-family:{FONT}">
<tr><td align="center" bgcolor="#4a1d5c" style="padding:28px 24px;background:#4a1d5c;background-image:linear-gradient(135deg,#4a1d5c,#be185d)">
<img src="{escape(logo_url)}" width="56" height="56" alt="" style="display:block;border-radius:12px;border:2px solid #ffffff">
<div style="font-size:12px;letter-spacing:3px;color:#ffd9e8;padding-top:12px">COMMUNITY LIBRARY</div>
<div style="font-family:{SERIF};font-size:26px;line-height:1.3;color:#ffffff;padding-top:6px">{escape(headline)}</div>
</td></tr>
<tr><td><table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>{stripes}</tr></table></td></tr>
<tr><td style="padding:28px 24px">
<div style="font-size:16px;line-height:1.6;color:#2b1d3a">{escape(body)}</div>
{card}
<table role="presentation" align="center" cellpadding="0" cellspacing="0" style="margin:24px auto 0"><tr>
<td bgcolor="#be185d" style="border-radius:30px"><a href="{escape(url)}" style="display:inline-block;padding:14px 32px;font-size:16px;font-weight:bold;color:#ffffff;text-decoration:none">Open in Community Library &rarr;</a></td>
</tr></table>
</td></tr>
<tr><td align="center" style="padding:18px 24px;border-top:1px solid #efdcea;font-size:12px;color:#615172">Books next door, stories to share.</td></tr>
</table>
</td></tr></table>
</body></html>"""
