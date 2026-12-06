"""Small dependency-free text helpers shared by novelty and diversity analysis."""
from __future__ import annotations

import math
import re
from collections import Counter

STOP = set("""a an and are as at be by for from has have in is it its of on or that the this to was were will with
into can not only each any all when which their them then than also may must should shall via per
click command line option options argument arguments value values python function method class new feature
""".split())
_SPLIT = re.compile(r"[A-Za-z][a-z]*|[0-9]+")


def stem(tok: str) -> str:
    """Tiny suffix stripper: plurals and -ing/-ed, enough to match choice/choices, alias/aliases."""
    if len(tok) <= 3:
        return tok
    if tok.endswith("ies") and len(tok) > 4:
        return tok[:-3] + "y"
    if tok.endswith(("sses", "xes", "zes", "ches", "shes")) or (tok.endswith("ses") and not tok.endswith("ases")
                                                              and len(tok) > 5):
        return tok[:-2]
    if tok.endswith("ses"):
        return tok[:-2]
    if tok.endswith("s") and not tok.endswith(("ss", "us", "is", "as")):
        return tok[:-1]
    if tok.endswith("ing") and len(tok) > 6:
        return tok[:-3]
    if tok.endswith("ed") and len(tok) > 5:
        return tok[:-2]
    return tok


def tokens(text: str, keep_stop: bool = False) -> list[str]:
    out = []
    for word in re.findall(r"[A-Za-z0-9_]+", text or ""):
        for part in word.replace("_", " ").split():
            for piece in _SPLIT.findall(part):
                t = stem(piece.lower())
                if len(t) > 1 and (keep_stop or t not in STOP):
                    out.append(t)
    return out


def token_set(text: str) -> set[str]:
    return set(tokens(text, keep_stop=True))


def term_stems(terms: list[str]) -> list[str]:
    return [stem(t.lower()) for t in terms]


def jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 0.0
    return len(a & b) / len(a | b)


class TfIdf:
    def __init__(self, docs: list[list[str]]):
        self.n = len(docs)
        df: Counter = Counter()
        for d in docs:
            df.update(set(d))
        self.idf = {t: math.log((1 + self.n) / (1 + c)) + 1 for t, c in df.items()}

    def vec(self, toks: list[str]) -> dict[str, float]:
        tf = Counter(toks)
        v = {t: (1 + math.log(c)) * self.idf.get(t, math.log(1 + self.n) + 1) for t, c in tf.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {t: x / norm for t, x in v.items()}

    @staticmethod
    def cosine(a: dict[str, float], b: dict[str, float]) -> float:
        if len(a) > len(b):
            a, b = b, a
        return sum(x * b.get(t, 0.0) for t, x in a.items())
