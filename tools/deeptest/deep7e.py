"""Deep test step 7e: mistakes put on purpose into copies of the owner's real scorecards (30 cards of every format, eight
kinds of mistake each), every one of which the site must catch: the card listed as a problem, put right and said so,
or left out, never read quietly as if it were right. python -I deep7e.py <save folder>"""
import sys, re, random
sys.path[:0] = ["/home/user/crciekt20206"]
from pathlib import Path
from ccstats.loader import Career
root = Path(sys.argv[1]) / "Scorecards"
rnd = random.Random(21)
allc = sorted(root.glob("*.txt"))
picked = rnd.sample([p for p in allc if "tst" in p.name or "4-day" in p.name or "ranji" in p.name], 10) + \
         rnd.sample([p for p in allc if any(k in p.name for k in ("odi", "50", "cup", "hazare"))], 10) + \
         rnd.sample([p for p in allc if any(k in p.name for k in ("ipl", "blast", "t20", "20 over", "bbl", "cpl"))], 10)
BAT = re.compile(r"^(\S.{14}\s+.*?)\s(\d+)(\s+)(\d+)(\s+)(\d+|-)(\s+)(\d+|-)\s*$")
BOWL = re.compile(r"^(\S.{14}\s+)([\d.]+)(\s+)(\d+)(\s+)(\d+)(\s+)(\d+)(\s+.*)$")

def batting_lines(lines):
    out, on = [], False
    for i, l in enumerate(lines):
        if re.search(r"\bR\s+B\s+4s\s+6s", l):
            on = True; continue
        if on and l.startswith("Extras"):
            on = False
        if on and BAT.match(l) and "not out" not in l and "dnb" not in l.lower():
            out.append(i)
    return out

def bowling_lines(lines):
    out, on = [], False
    for i, l in enumerate(lines):
        if re.search(r"\bO\s+M\s+R\s+W", l):
            on = True; continue
        if on and l.startswith("Fall of"):
            on = False
        if on and BOWL.match(l):
            out.append(i)
    return out

def mutations(text):
    L = text.split("\n")
    bl, wl = batting_lines(L), bowling_lines(L)
    fow = [i for i, l in enumerate(L) if re.match(r"^\s*\d+-\d+(\s+\d+-\d+)*\s*$", l)]
    tot = [i for i, l in enumerate(L) if l.startswith("TOTAL")]
    out = {}
    if bl:
        x = L[:]; m = BAT.match(x[bl[0]]); x[bl[0]] = f"{m.group(1)} {int(m.group(2)) + 7}{m.group(3)}{m.group(4)}{m.group(5)}{m.group(6)}{m.group(7)}{m.group(8)}"
        out["a batter's runs 7 too many"] = x
        x = L[:]; m = BAT.match(x[bl[0]]); x[bl[0]] = f"{m.group(1)} {m.group(2)}{m.group(3)}{m.group(4)}{m.group(5)}{int(m.group(2)) // 4 + 3}{m.group(7)}{m.group(8)}"
        out["more fours than the runs allow"] = x
    if tot:
        x = L[:]; x[tot[0]] = re.sub(r"(\d+)\s*$", lambda mm: str(int(mm.group(1)) + 5), x[tot[0]])
        out["the total 5 too many"] = x
    if wl:
        x = L[:]; m = BOWL.match(x[wl[0]]); x[wl[0]] = f"{m.group(1)}{m.group(2)}{m.group(3)}{m.group(4)}{m.group(5)}{m.group(6)}{m.group(7)}{int(m.group(8)) + 1}{m.group(9)}"
        out["a bowler with one wicket too many"] = x
        x = L[:]; m = BOWL.match(x[wl[0]]); x[wl[0]] = f"{m.group(1)}{m.group(2)}{m.group(3)}{m.group(4)}{m.group(5)}{int(m.group(6)) + 9}{m.group(7)}{m.group(8)}{m.group(9)}"
        out["a bowler's runs 9 too many"] = x
    if fow:
        x = L[:]; parts = x[fow[0]].split()
        # a later wicket strictly below an earlier one (the first pair whose earlier score is above 0)
        k = next((i for i in range(1, len(parts)) if int(parts[i - 1].split("-")[1]) > 0), None)
        if k is not None:
            w, _ = parts[k].split("-"); parts[k] = f"{w}-{int(parts[k - 1].split('-')[1]) - 1}"
            x[fow[0]] = "  ".join(parts); out["a fall of wicket going down"] = x
        x = L[:]; parts = x[fow[0]].split(); w, s = parts[0].split("-"); parts[0] = f"{w}-9999"
        x[fow[0]] = "  ".join(parts); out["a wicket above the total"] = x
    res = [i for i, l in enumerate(L) if re.search(r"won by (\d+) runs", l)]
    if res:
        x = L[:]; x[res[-1]] = re.sub(r"won by (\d+) runs", lambda mm: f"won by {int(mm.group(1)) + 30} runs", x[res[-1]])
        out["the winning margin wrong"] = x
    return out

caught = missed = 0
miss = []
for p in picked:
    text = p.read_text(errors="replace")
    for what, lines in mutations(text).items():
        t = "\n".join(lines)
        if t == text:
            continue
        c = Career.build("x", [(p.name, t.encode())])
        flags = []
        if len(c.problems): flags.append("problem")
        if len(getattr(c, "guesses", [])): flags.append("put right by a guess")
        if len(getattr(c, "corrections", [])): flags.append("put right")
        if len(c.leftovers): flags.append("left out")
        if any(r.status == "failed" for r in getattr(c, "report", [])): flags.append("not read")
        if c.matches.empty and "not read" not in flags: flags.append("not read")
        if len(c.matches) and c.matches.margin_note.str.startswith("Rain-affected", na=False).any():
            flags.append("said to be a rain-rule margin (one-innings games: the card can't tell)")
        if flags:
            caught += 1
        else:
            missed += 1; miss.append(f"{p.name}: {what}")
print(f"{caught + missed} mistakes put in, {caught} caught, {missed} read quietly"); print("\n".join(miss[:60]))
