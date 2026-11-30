"""Procedural languages.

Each culture gets a language built from its inspirations' sound inventories, with
per-language mutations (dropped phonemes, reweighted frequencies). Cultures that share
a proto-language inherit most of its vocabulary through a couple of sound changes, so
related peoples have visibly related names.

Words are generated lazily per concept with a concept-specific seed, so the lexicon is
stable regardless of the order in which words are requested.
"""
from __future__ import annotations

import re

from ..rng import Rng, derive_seed
from .inspirations import get_inspiration

GLOSS = {
    "harbor": "harbour", "meeting": "meeting of waters", "ford": "ford", "hold": "stronghold", "camp": "camp",
    "people": "the people", "land": "land", "realm": "realm", "coin": "coin",
}

SOUND_CHANGES = [("k", "ch"), ("p", "f"), ("t", "d"), ("s", "sh"), ("a", "e"), ("o", "u"), ("e", "i"), ("d", "t"),
                 ("b", "v"), ("g", "k"), ("r", "l"), ("u", "o"), ("i", "e"), ("n", "m")]


# Context-sensitive changes used when a daughter language splits from its parent. They
# stack on top of the parent's own changes, so each generation drifts further.
CONTEXT_CHANGES = [
    ("t became d between vowels", r"(?<=[aeiou])t(?=[aeiou])", "d"),
    ("k became ch before i and e", r"k(?=[ie])", "ch"),
    ("final vowels were lost", r"(?<=[^aeiouy][aeiouy][^aeiouy])[aeiou]$", ""),
    ("s was lost before p, t and k", r"s(?=[ptk])", ""),
    ("ai became e", r"ai", "e"),
    ("au became o", r"au", "o"),
    ("p became f between vowels", r"(?<=[aeiou])p(?=[aeiou])", "f"),
    ("doubled consonants were simplified", r"([^aeiou])\1", r"\1"),
    ("g softened to y before i and e", r"g(?=[ie])", "y"),
    ("a was rounded to o before n and m", r"a(?=[nm])", "o"),
]


def _rank_weights(items: list[str], rng: Rng) -> list[float]:
    return [(1.0 / (i + 1) ** 0.75) * rng.uniform(0.55, 1.5) for i in range(len(items))]


class Language:
    def __init__(self, inspirations: list[list], seed: int, proto: "Language | None" = None, daughter: bool = False,
                 donor: "Language | None" = None):
        self.seed = seed
        self.donor = donor            # a fusion language borrows part of its vocabulary from its second parent
        rng = Rng(derive_seed(seed, "phonology"))
        primary = get_inspiration(inspirations[0][0])
        self.primary = primary
        inv: dict[str, dict[str, float]] = {"onsets": {}, "vowels": {}, "codas": {}, "patterns": {}}
        for key, weight in inspirations:
            insp = get_inspiration(key)
            for field, text in (("onsets", insp.onsets), ("vowels", insp.vowels), ("codas", insp.codas),
                                ("patterns", insp.patterns)):
                items = text.split()
                for item, w in zip(items, _rank_weights(items, rng)):
                    inv[field][item] = inv[field].get(item, 0.0) + w * weight
        for field in ("onsets", "vowels", "codas"):
            items = sorted(inv[field].items(), key=lambda kv: -kv[1])
            keep = max(3, int(len(items) * 0.6))
            items = items[:keep] + [kv for kv in items[keep:] if rng.random() < 0.6]
            inv[field] = dict(items)
        self.onsets = list(inv["onsets"].keys())
        self.onset_w = list(inv["onsets"].values())
        self.vowels = list(inv["vowels"].keys())
        self.vowel_w = list(inv["vowels"].values())
        self.codas = list(inv["codas"].keys())
        self.coda_w = list(inv["codas"].values())
        self.patterns = list(inv["patterns"].keys())
        self.pattern_w = list(inv["patterns"].values())
        self.root_syl = primary.root_syllables
        self.morph_syl = primary.morpheme_syllables
        self.head_first = primary.head_first
        self.orthography = primary.orthography
        self.forbidden = primary.forbidden
        self.onset_requires = primary.onset_requires
        self.onset_forbids = primary.onset_forbids
        self.proto = proto
        self.changes = []
        if proto is not None:
            inventory = set(self.onsets) | set(self.vowels) | set(self.codas)
            valid = [c for c in SOUND_CHANGES if c[1] in inventory and c[0] in inventory]
            self.changes = rng.sample(valid, min(len(valid), rng.randint(1, 2)))
        self.context_changes: list[tuple[str, str, str]] = []
        if daughter:
            crng = Rng(derive_seed(seed, "context-changes"))
            self.context_changes = crng.sample(CONTEXT_CHANGES, crng.randint(1, 2))
        self._lex: dict[str, str] = {}
        self.adj_suffix = rng.choice(["ian", "ese", "ic", "ish", "i", "an"])

    # ------------------------------------------------------------- phonology
    def _syllable(self, rng: Rng, pattern: str) -> str:
        onset = ""
        vowel = rng.weighted(self.vowels, self.vowel_w)
        seen_v = False
        coda = ""
        for ch in pattern:
            if ch == "V":
                seen_v = True
            elif ch == "C" and not seen_v:
                for _ in range(8):
                    onset = rng.weighted(self.onsets, self.onset_w)
                    if onset == "_":
                        onset = ""
                    req = self.onset_requires.get(onset)
                    forb = self.onset_forbids.get(onset, ())
                    if req and not vowel.startswith(tuple(req)):
                        continue
                    if forb and vowel.startswith(tuple(forb)):
                        continue
                    break
                else:
                    onset = ""
            elif ch == "C" and seen_v and self.codas:
                coda = rng.weighted(self.codas, self.coda_w)
        return onset + vowel + coda

    def _spell(self, word: str) -> str:
        for a, b in self.orthography:
            word = word.replace(a, b)
        return word

    def word(self, rng: Rng, n_syllables: int) -> str:
        best = ""
        for _ in range(12):
            sylls = [self._syllable(rng, rng.weighted(self.patterns, self.pattern_w)) for _ in range(n_syllables)]
            w = self._spell("".join(sylls))
            if not w:
                continue
            bad = any(f in w for f in self.forbidden)
            vowel_runs = any(w[i] == w[i + 1] and w[i] in "aeiouy" for i in range(len(w) - 1)) \
                or _max_vowel_run(w) > (2 if len(self.codas) else 3)
            cons_run = _max_consonant_run(w) > 3
            if not bad and not vowel_runs and not cons_run and 2 <= len(w) <= 11:
                return w
            best = best or w
        return best or "a"

    def morpheme(self, concept: str) -> str:
        if concept in self._lex:
            return self._lex[concept]
        rng = Rng(derive_seed(self.seed, "lex", concept))
        if self.donor is not None and Rng(derive_seed(self.seed, "loan", concept)).random() < 0.38:
            w = self._spell(self.donor.morpheme(concept)) or self.donor.morpheme(concept)
            self._lex[concept] = w
            return w
        if self.proto is not None and rng.random() < (0.9 if self.context_changes else 0.75):
            w = self._evolve(self.proto.morpheme(concept))
        else:
            w = self.word(rng, rng.randint(*self.morph_syl))
        self._lex[concept] = w
        return w

    def root(self, concept: str, salt: int = 0) -> str:
        """A longer stand-alone word (names of peoples, houses, deities)."""
        key = f"root:{concept}:{salt}"
        if key in self._lex:
            return self._lex[key]
        rng = Rng(derive_seed(self.seed, "root", concept, salt))
        if self.proto is not None and salt == 0 and rng.random() < (0.95 if self.context_changes else 0.6):
            w = self._evolve(self.proto.root(concept).lower())
        else:
            lo, hi = self.root_syl
            w = ""
            for _ in range(6):
                w = self.word(rng, max(2, rng.randint(lo, hi)))
                if len(w) >= 4:
                    break
        self._lex[key] = cap(w)
        return self._lex[key]

    def _evolve(self, word: str) -> str:
        """Apply this language's sound changes to a word inherited from its parent."""
        w = word
        for a, b in self.changes:
            w = w.replace(a, b)
        for _, pattern, repl in self.context_changes:
            changed = re.sub(pattern, repl, w)
            if len(changed) >= 2:
                w = changed
        return self._spell(w)

    def describe_changes(self) -> list[str]:
        return [f"{a} became {b}" for a, b in self.changes] + [label for label, _, _ in self.context_changes]

    def compound(self, concepts: list[str]) -> str:
        parts = [self.morpheme(c) for c in concepts]
        if self.head_first and len(parts) > 1:
            parts = parts[::-1]
        out = parts[0]
        for p in parts[1:]:
            if out and p and out[-1] not in "aeiouy" and p[0] not in "aeiouy" and \
                    _max_consonant_run(out[-2:] + p[:2]) > 2:
                out += self.vowels[0][0] if self.vowels else "a"
            out += p
        return cap(out)

    def given_name(self, rng: Rng) -> str:
        return cap(self.word(rng, rng.randint(*self.root_syl)))

    def adjective(self, name: str) -> str:
        return english_adjective(name, self.adj_suffix)


def _max_consonant_run(w: str) -> int:
    best = run = 0
    for ch in w:
        if ch.isalpha() and ch.lower() not in "aeiouy":
            run += 1
            best = max(best, run)
        else:
            run = 0
    return best


def _max_vowel_run(w: str) -> int:
    best = run = 0
    for ch in w:
        if ch.lower() in "aeiouy":
            run += 1
            best = max(best, run)
        else:
            run = 0
    return best


def cap(w: str) -> str:
    return w[:1].upper() + w[1:]


def english_adjective(name: str, consonant_suffix: str = "ian") -> str:
    low = name.lower()
    if not low:
        return name
    if low.endswith("ia") or low.endswith("a"):
        return name + "n"
    if low[-1] in "iu":
        return name + "an"
    if low.endswith("e"):
        return name[:-1] + "ean"
    if low.endswith("o"):
        return name + "an"
    if low.endswith("y"):
        return name[:-1] + "ian"
    if consonant_suffix == "ish" and len(name) > 6:
        consonant_suffix = "ian"
    return name + consonant_suffix
