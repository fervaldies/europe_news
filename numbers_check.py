"""One meaning per number, however it's written: 1.5 million = 1,500,000 = 1.5m = 1.5e+06 = 'one and a half million'.
English, Spanish, Portuguese and Indonesian. facts(text) → [(value, percent?)]; supported(v, unit, facts) → True/False."""
import re, unicodedata
SCALE = {"thousand": 1e3, "k": 1e3, "mil": 1e3, "ribu": 1e3, "million": 1e6, "millions": 1e6, "m": 1e6, "mn": 1e6, "mln": 1e6, "millon": 1e6,
         "millones": 1e6, "milhao": 1e6, "milhoes": 1e6, "juta": 1e6, "billion": 1e9, "billions": 1e9, "bn": 1e9, "b": 1e9, "bilhao": 1e9,
         "bilhoes": 1e9, "miliar": 1e9, "trillion": 1e12, "tn": 1e12, "trn": 1e12, "billon": 1e12, "billones": 1e12, "trilhao": 1e12,
         "trilhoes": 1e12, "triliun": 1e12, "crore": 1e7, "lakh": 1e5}
W = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
                                "seventeen eighteen nineteen".split())}
W |= {w: 10 * (i + 2) for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())}
W |= {w: i for i, w in enumerate("cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince".split()) if i > 1}
W |= {w: i for i, w in enumerate("zero um dois tres quatro cinco seis sete oito nove dez onze doze".split()) if i > 1}
W |= {w: i for i, w in enumerate("nol satu dua tiga empat lima enam tujuh delapan sembilan sepuluh".split()) if i > 1}
PCT = r"(?:%|per ?cent\b|pct\b|por ciento\b|por cento\b|persen\b|percentage points?\b)"
SC = "|".join(sorted((k for k in SCALE if len(k) > 1), key=len, reverse=True))
NUM = re.compile(rf"(?<![\w.,])([-−–]?)(\d[\d.,\u00a0\u202f']*\d|\d)(?:\s?({SC})\b|([kmb])\b(?!\w))?(?:\s(millones|juta)\b)?(\s?{PCT})?")
WORD = "|".join(sorted(W, key=len, reverse=True))
WORDS = re.compile(rf"\b((?:{WORD})(?:[- ](?:{WORD}))?)(?:\s(hundred))?(?:\s(?:and a half\s)?({SC}))?\b(\s?{PCT})?")
FRACTIONS = {"half of": 50, "a half": 50, "one in two": 50, "a third": 33.3, "one third": 33.3, "one in three": 33.3, "two thirds": 66.7, "a quarter": 25,
             "one in four": 25, "three quarters": 75, "one in five": 20, "a fifth": 20, "one in ten": 10, "la mitad": 50, "metade": 50}


def plain(s):
    s = unicodedata.normalize("NFKD", str(s).lower().replace("’", "'"))
    return re.sub(r"[ \t\n]+", " ", "".join(c for c in s if not unicodedata.combining(c)))


def readings(m):
    """The value(s) one written number can have: 1,500 is 1500 or (with a comma for decimals) 1.5."""
    m = re.sub(r"[\u00a0\u202f']", "", m)
    if re.fullmatch(r"\d{1,3}([.,]\d{3})+", m):
        whole = float(re.sub(r"[.,]", "", m))
        # '69.075' alone is unclear (Spanish thousands or three decimals), so both readings count; 1,234,567 isn't
        return [whole, float(m.replace(",", "."))] if len(re.findall(r"[.,]", m)) == 1 else [whole]
    seps = re.findall(r"[.,]", m)
    if len(seps) == 1:
        return [float(m.replace(",", "."))]
    if len(set(seps)) == 2:                                       # 1,234.5 or 1.234,5: the last one is the decimal
        a, b = re.split(r"[.,](?=\d+$)", m)
        return [float(re.sub(r"[.,]", "", a) + "." + b)]
    return [float(re.sub(r"[.,]", "", m))]


def facts(text):
    t, out = plain(text), []
    for s, m, sc, sh, sc2, p in NUM.findall(t):
        for v in readings(m):
            v *= SCALE.get(sc or sh, 1) * (1e6 if sc2 and sc in ("mil", "ribu") else 1)    # '1.500 mil millones' = 1.5e12
            out.append((-v if s else v, bool(p)))
    for w, hundred, sc, p in WORDS.findall(t):
        parts = re.split(r"[- ]", w)
        v = sum(W[x] for x in parts) if len(parts) == 1 or (W[parts[0]] >= 20 and W[parts[1]] < 10) else W[parts[0]]
        v = v * (100 if hundred else 1) * SCALE.get(sc, 1)
        out.append((float(v), bool(p)))
        if "and a half" in t and sc and f"{w} and a half {sc}" in t:
            out.append(((v / SCALE[sc] + .5) * SCALE[sc], bool(p)))
    out += [(float(x), True) for k, v in FRACTIONS.items() if re.search(rf"\b{k}\b", t) for x in (v, round(v))]
    return out


def unit_scale(unit):
    for w in re.findall(r"[a-z]+", plain(unit)):
        if w in SCALE and (len(w) > 1):
            return SCALE[w]
    return 1


def supported(v, unit, F, decimals=1):
    """True when the text gives this number. A % must be a % in the text; '1.5' with unit 'million' must be 1.5 million there."""
    v, pct = float(v), "%" in str(unit) or "cent" in str(unit)
    k = unit_scale(unit)
    want = v * k
    tol = max(.5 * 10 ** -max(0, int(decimals)) * k, 1e-9) if abs(want) < 1e5 or k > 1 else abs(want) * 5e-4
    return any(abs(abs(want) - abs(x)) <= tol + 1e-9 * abs(want) and (p or not pct) for x, p in F)


def unused_zeros(c):
    """The AI fills fields it doesn't use with 0 (and a baseline is 0): those zeros aren't claims, so they go away."""
    c = dict(c)
    for k in ("previous", "change", "from_rank"):
        if c.get(k) == 0:
            c[k] = None
    if c.get("band") in ([0, 0], [0.0, 0.0]):
        c["band"] = None
    if c.get("chart") == "range":
        c["rows"] = [{k: (None if v == 0 and k in ("value", "margin") else v) for k, v in r.items()} for r in c.get("rows") or []]
    return c
