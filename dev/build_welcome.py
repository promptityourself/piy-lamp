"""Build genie/explained/piy-genie-welcome-explained.html from dev/welcome-template.html.

The footer (credit line, motto line and follow links) is read fresh from the Prompt It
Yourself brand API every build, so the page always carries the latest version. No copy of
the API answer is kept. Run: python dev/build_welcome.py  (then dev/fingerprints.py).
"""
import html
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "https://promptityourself.com/api/brand.json"
UTM = "utm_source=piylamp&utm_medium=referral&utm_campaign=project"
OUT = ROOT / "genie" / "explained" / "piy-genie-welcome-explained.html"


def find(obj, key):
    if isinstance(obj, dict):
        if key in obj:
            return obj[key]
        for v in obj.values():
            hit = find(v, key)
            if hit is not None:
                return hit
    return None


def main():
    req = urllib.request.Request(API, headers={"User-Agent": "piy-lamp-build"})
    brand = json.load(urllib.request.urlopen(req, timeout=20))
    footer = find(brand, "footer") or {}
    handles = find(brand, "handles") or []
    one_line = find(brand, "oneLine") or ""
    text = footer.get("text") or "Made by Prompt It Yourself"
    e = html.escape
    tile = (ROOT / "dev" / "tile.svg").read_text(encoding="utf-8").strip()
    tile2 = tile.replace('id="ground"', 'id="ground2"').replace("url(#ground)", "url(#ground2)")
    links = "".join(f'<a href="{e(h["url"])}" target="_blank" rel="noopener">{e(h["platform"])}</a>'
                    for h in handles if h.get("url") and h.get("platform"))
    foot = (f'<a class="made" href="https://promptityourself.com/?{e(UTM)}">{tile2}<span>{e(text)}</span></a>'
            + (f'<p class="tag">{e(one_line)}</p>' if one_line else "")
            + (f'<div class="fol"><b>Follow us</b>{links}</div>' if links else "")
            + '<p class="note2">Screens show Claude Code. Other agents look a little different but work the same way.</p>')
    page = (ROOT / "dev" / "welcome-template.html").read_text(encoding="utf-8")
    page = page.replace("__TILE_SMALL__", tile2).replace("__TILE__", tile).replace("__FOOT__", foot)
    assert "__" not in page.replace("__proto__", ""), "a placeholder was left"
    assert "\u2014" not in page and "\u2013" not in page, "no em or en dashes"
    OUT.write_text(page, encoding="utf-8", newline="")
    print(f"built {OUT.relative_to(ROOT)} with {len(handles)} follow links")


if __name__ == "__main__":
    main()
