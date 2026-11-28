"""Post-answer grounding check: every number in the model's reply must match a fact
returned by a tool in this conversation (or appear in the user's own message).
Ungrounded numbers -> the app re-prompts once, then shows an 'unverified' badge.
"""
import re

NUM = re.compile(r"(?<![A-Za-z0-9,.-])(₹\s?)?(\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?)\s?(%|pts?|points|L|lakh|k)?(?![A-Za-z0-9])", re.I)


def _candidates(f):
    v = f.get("value")
    if v is None or isinstance(v, bool):
        return set()
    v = float(v)
    out = {round(v, 2), round(v), round(v, 1)}
    if f.get("unit") == "pct":
        out |= {round(v * 100), round(v * 100, 1), round(v * 100, 2)}
    if abs(v) >= 1000:
        out |= {round(v / 1e5, 1), round(v / 1e5, 2), round(v / 1e3, 1), round(v / 1e3)}  # lakh / thousand
    out |= {abs(x) for x in list(out)}
    return out


def check(answer: str, facts: dict, user_text: str = "", allow_small: int = 12):
    allowed = set()
    for f in facts.values():
        allowed |= _candidates(f)
    user_nums = {float(m.group(2).replace(",", "")) for m in NUM.finditer(user_text)}
    bad = []
    for fid in dict.fromkeys(re.findall(r"\bF-[0-9A-Za-z]+\b", answer)):   # a cited id must be a fact this conversation saw
        if fid not in facts:
            bad.append(f"{fid} (unknown fact id)")
    text = re.sub(r"\[F-[0-9a-f]{8}\]", "", answer)                  # citation markers
    text = re.sub(r"\b20\d\d-\d\d-\d\d\b", "", text)                 # ISO dates
    text = re.sub(r"\b\d{1,2} (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w*", "", text)
    text = re.sub(r"\b(C|T|R|E|L|R)\d+\b|\bD-\d+\b|\b20\d\d\b", "", text)  # ids, D-7, years
    for m in NUM.finditer(text):
        raw = m.group(2)
        n = float(raw.replace(",", ""))
        if n <= allow_small or n in user_nums:
            continue
        if any(abs(n - a) < 1e-9 for a in allowed):
            continue
        bad.append(m.group(0).strip())
    return {"grounded": not bad, "ungrounded_numbers": bad}
