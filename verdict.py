import re

def norm(s):
    return re.sub(r"\s+", " ", s).strip().lower()

def quote_ok(quote, text):
    return len(quote) > 20 and norm(quote) in norm(text)

def verdict(stances):
    s, c = "supports" in stances, "contradicts" in stances
    if s and c: return "Mixed"
    if s: return "Supported"
    if c: return "Contradicted"
    return "Insufficient evidence"
