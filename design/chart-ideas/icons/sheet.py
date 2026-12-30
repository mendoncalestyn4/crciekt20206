"""The sheet the owner picks from: the icons as they are now, then each set, labelled. python sheet.py OUT.html PICTURES_DIR NOW.txt (needs bebas.woff2 and inter.woff2 beside OUT.html)"""
import sys
from pathlib import Path

WAYS = ("Caught", "Bowled", "Lbw", "Run out", "Stumped", "Cup")
ICONS = {"Trophy": "🏆", "Target": "🎯", "Star": "⭐", "Bat and ball": "🏏", "Medal": "🏅", "Forecast": "🔮", "Ground": "🏟️", "On fire": "🔥", "Notes": "📝", "Defence": "🛡️", "Idea": "💡", "Calendar": "📅", "Going up": "📈", "Good": "✅", "Take care": "⚠️", "Not seen": "👻"}
SETS = (("SET 1", "Natural", "real colours, no shine", "real"), ("SET 2", "Soft", "rounded shapes, soft colours", "soft"), ("SET 3", "2D drawing", "plain colours with a clean line round them", "flat"))


def main():
    out, pics, now = Path(sys.argv[1]), Path(sys.argv[2]).resolve(), Path(sys.argv[3]).read_text(encoding="utf-8").split("\n")
    pic = lambda look, n: f'<img src="file://{pics}/{look}-{n.lower().replace(" ", "_")}.png">'  # noqa: E731
    rows = [("ORIGINAL", "", "as it is now", now[:6], [f'<span class="emo">{e}</span>' for e in ICONS.values()])] + [(k, name, what, [pic(look, n) for n in WAYS], [pic(look, n) for n in ICONS]) for k, name, what, look in SETS]
    body = "".join(f'<section><h2><i>{k}</i><span><b>{name}</b>{": " if name else ""}{what}</span></h2><div class="ways">{"".join(f"<figure>{x}<figcaption>{n}</figcaption></figure>" for x, n in zip(big, WAYS))}</div>'
                   f'<div class="ics">{"".join(f"<figure>{x}<figcaption>{n}</figcaption></figure>" for x, n in zip(small, ICONS))}</div></section>' for k, name, what, big, small in rows)
    out.write_text(f"""<!doctype html><meta charset=utf-8><style>@font-face{{font-family:Bebas;src:url(bebas.woff2)}}@font-face{{font-family:Inter;src:url(inter.woff2);font-weight:100 900}}
body{{margin:0;background:#dfe6f1;font-family:Inter;color:#16233f;width:1240px}}section{{margin:18px;padding:16px 22px 18px;background:#fff;border-radius:18px;box-shadow:0 2px 10px #0a163322}}h2{{display:flex;align-items:center;gap:16px;margin:0 0 6px;font:500 20px Inter}}
h2 i{{font:400 34px/1 Bebas;letter-spacing:.04em;background:#16233f;color:#ffd45e;border-radius:10px;padding:8px 16px 5px}}.ways{{display:grid;grid-template-columns:repeat(6,1fr);align-items:end}}figure{{margin:0;text-align:center}}.ways img{{width:186px;height:186px}}.wayp{{height:128px;margin:26px 0 32px;max-width:100%}}
.ways figcaption{{font:400 26px/1 Bebas;letter-spacing:.03em;margin-top:2px}}.ics{{display:grid;grid-template-columns:repeat(8,1fr);gap:12px 0;margin-top:14px;border-top:1px solid #d5ddea;padding-top:14px}}.ics img{{width:92px;height:92px}}.ics figcaption{{font:500 13px Inter;color:#4b5a78}}.emo{{font-size:56px;line-height:92px}}</style>{body}""", encoding="utf-8")


if __name__ == "__main__":
    main()
