"""Optional LLM prose layer.

The LLM never invents the world. For an entity we build a *fact sheet* from the
structured data (names, numbers, dates, relations, events), ask the model for prose
that uses only those facts and cites entities with the same ``[[kind:id]]`` tokens
the rest of the app uses, then *validate* the result against the fact sheet:

* every entity token must be one we supplied,
* every number must match a fact (years exactly, quantities within 15 %),
* capitalised words that are neither known names nor in the facts are flagged.

The world is fully usable without any of this; templated descriptions always exist.

Configuration (environment):
    WORLDGEN_LLM        auto (default) | anthropic | off
    WORLDGEN_LLM_MODEL  defaults to claude-opus-5-5
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass

TOKEN_RE = re.compile(r"\[\[(\w+):(-?\d+)(?:\|(\w+))?\]\]")
NUMBER_RE = re.compile(r"(?<![\w\[:])(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)(\s*(?:million|billion|thousand))?", re.I)
WORD_RE = re.compile(r"\b[A-Z][a-zA-Z'\-]{2,}\b")
COMMON = set("""The This That These Those Its It Their They Today Over Under After Before During Since Despite Though
Although While When Where Which Who Whose Once Yet Still Now Here There Many Most Some Few Both Each Every Such
Much More Less Under Across Along Among Between Beyond Within Without Through Throughout Against Toward Towards
However Moreover Meanwhile Indeed Still Thus Hence Later Earlier First Second Third Fourth Fifth North South East
West Northern Southern Eastern Western Kingdom Empire Republic Realm Holy Free City Federal Union State Commonwealth
Confederation Directorate Dominion Colony Commune Restoration Principality Chiefdom Combine Serene Arcane River
Mountains Range Hills Lake Sea Ocean Gulf Island Salt Flats House Clan Faith Way Pantheon Spirit Ways Ancestor Rites
Worship Temple Palace Castle Fort Walls Bridge Market Exchange Light University Academy Observatory Assembly Tower
Monument Station Stadium Spaceport Dome Arcology Elevator Battle Siege Treaty War Plague Years Succession King Queen
Emperor Empress Prince Princess Chief High Priest Priestess President Chancellor Chair Marshal Archmage Governor
Director Chief Executive Warlord Speaker Steward Archon Magistrate Great Old New Reformed True Pure Landfall Collapse""".split())


class LLMError(Exception):
    pass


@dataclass
class FactSheet:
    kind: str
    entity_id: int
    title: str
    facts: list[str]
    entities: dict[str, str]          # token -> display name

    def render(self) -> str:
        lines = [f"SUBJECT: {self.title} (write about [[{self.kind}:{self.entity_id}]])", "", "FACTS:"]
        lines += [f"- {f}" for f in self.facts]
        lines += ["", "ENTITY TOKENS (write the token instead of the name):"]
        lines += [f"{tok} = {name}" for tok, name in self.entities.items()]
        return "\n".join(lines)


def _numbers(text: str) -> list[float]:
    out = []
    for m in NUMBER_RE.finditer(text):
        raw, scale = m.group(1).replace(",", ""), (m.group(2) or "").strip().lower()
        try:
            v = float(raw)
        except ValueError:
            continue
        v *= {"million": 1e6, "billion": 1e9, "thousand": 1e3}.get(scale, 1)
        out.append(v)
    return out


def validate(text: str, sheet: FactSheet) -> dict:
    allowed_tokens = {f"{k}:{i}" for k, i, _ in (TOKEN_RE.findall(t)[0] for t in sheet.entities)}
    allowed_tokens.add(f"{sheet.kind}:{sheet.entity_id}")
    used = {f"{k}:{i}" for k, i, _ in TOKEN_RE.findall(text)}
    unknown_entities = sorted(used - allowed_tokens)

    fact_text = "\n".join(sheet.facts)
    fact_numbers = _numbers(fact_text)
    stripped = TOKEN_RE.sub(" ", text)
    unsupported = []
    for n in _numbers(stripped):
        if n < 10:
            continue                     # small counts ("two wars") are not checked
        if n.is_integer() and 1 <= n <= 9999 and n in fact_numbers:
            continue
        if any(abs(n - f) <= 0.15 * max(f, 1) for f in fact_numbers if f >= 10):
            continue
        unsupported.append(n)

    vocab = set(WORD_RE.findall(fact_text)) | COMMON
    for name in sheet.entities.values():
        vocab.update(WORD_RE.findall(name))
    unknown_names = []
    for sentence in re.split(r"(?<=[.!?])\s+", stripped):
        words = WORD_RE.findall(sentence)
        for i, w in enumerate(words):
            if w in vocab or (i == 0 and sentence.strip().startswith(w)):
                continue
            unknown_names.append(w)
    unknown_names = sorted(set(unknown_names))
    ok = not unknown_entities and not unsupported and len(unknown_names) <= 2
    return {"ok": ok, "unknown_entities": unknown_entities,
            "unsupported_numbers": [round(x, 2) for x in unsupported][:10],
            "unrecognised_names": unknown_names[:12]}


SYSTEM_PROMPT = """You write encyclopedic prose for an atlas of a fictional world.

Rules:
- Use only the facts provided. Do not add events, people, places, dates or numbers that are not in the facts.
- Refer to entities by writing their token exactly as given (for example [[country:3]]), never by a plain name.
- You may interpret and connect facts (causes, consequences, what a fact implies), but keep interpretation modest
  and grounded in the facts given.
- Write two or three paragraphs, about 180-260 words in total, in a measured, encyclopedic voice.
- Plain prose only: no headings, lists or markdown."""


class NullProvider:
    name = "none"
    model = None

    def available(self) -> bool:
        return False

    def write(self, sheet: FactSheet) -> str:
        raise LLMError("No LLM provider is configured. Set ANTHROPIC_API_KEY (or WORLDGEN_LLM=anthropic) to enable it.")


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, model: str):
        self.model = model
        self._client = None

    def available(self) -> bool:
        return True

    def _get_client(self):
        if self._client is None:
            import anthropic
            self._client = anthropic.Anthropic()
        return self._client

    def write(self, sheet: FactSheet) -> str:
        import anthropic

        client = self._get_client()
        try:
            response = client.beta.messages.create(
                model=self.model,
                max_tokens=4000,
                system=SYSTEM_PROMPT,
                output_config={"effort": "medium"},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                messages=[{"role": "user", "content": sheet.render()}],
            )
        except anthropic.AuthenticationError as e:
            raise LLMError("The LLM provider rejected the credentials.") from e
        except anthropic.RateLimitError as e:
            raise LLMError("The LLM provider is rate limiting requests; try again shortly.") from e
        except anthropic.APIStatusError as e:
            raise LLMError(f"LLM provider error ({e.status_code}).") from e
        except anthropic.APIConnectionError as e:
            raise LLMError("Could not reach the LLM provider.") from e
        if response.stop_reason == "refusal":
            raise LLMError("The model declined to write this description.")
        text = "".join(b.text for b in response.content if b.type == "text").strip()
        if not text:
            raise LLMError("The model returned no text.")
        return text


def get_provider():
    mode = os.environ.get("WORLDGEN_LLM", "auto").lower()
    model = os.environ.get("WORLDGEN_LLM_MODEL", "claude-opus-5-5")
    if mode == "off":
        return NullProvider()
    if mode == "anthropic" or os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return AnthropicProvider(model)
    return NullProvider()


# ------------------------------------------------------------------ fact sheets
class _Resolver:
    """Resolves tokens to plain names from a client payload."""

    def __init__(self, payload: dict):
        E = payload["entities"]
        self.names = {
            "country": {c["id"]: c.get("name", "") for c in E["countries"]},
            "settlement": {s["id"]: s.get("name", "") for s in E["settlements"]},
            "figure": {f["id"]: f.get("name", "") for f in E["figures"]},
            "culture": {c["id"]: c.get("name", "") for c in E["cultures"]},
            "religion": {r["id"]: r.get("name", "") for r in E["religions"]},
            "feature": {f["id"]: f.get("name", "") for f in E["features"]},
            "dynasty": {d["id"]: d.get("display", d.get("name", "")) for d in E["dynasties"]},
            "landmark": {l["id"]: l.get("name", "") for l in E["landmarks"]},
            "event": {e["id"]: e.get("title", "") for e in E["events"]},
        }
        self.adjectives = {c["id"]: c.get("adjective", "") for c in E["countries"]}
        renamed = {k for k, v in (payload.get("overrides") or {}).items() if v.get("name")}
        self.short = {f["id"]: f.get("short") for f in E["figures"] if f.get("short") and f"figure:{f['id']}" not in renamed}
        self.family = {f["id"]: f.get("family") or f.get("short") for f in E["figures"]
                       if (f.get("family") or f.get("short")) and f"figure:{f['id']}" not in renamed}
        self.culture_adj = {c["id"]: c.get("adjective", "") for c in E["cultures"]}
        self.seen: dict[str, str] = {}

    def name(self, kind: str, id_: int, form: str | None = None) -> str:
        if form == "adj":
            src = self.adjectives if kind == "country" else self.culture_adj if kind == "culture" else {}
            if id_ in src:
                return src[id_]
        if kind == "figure" and form in ("short", "family"):
            v = (self.short if form == "short" else self.family).get(id_)
            if v:
                return self.plain(v)
        raw = self.names.get(kind, {}).get(id_, f"{kind} {id_}")
        return self.plain(raw)

    def plain(self, text: str) -> str:
        return TOKEN_RE.sub(lambda m: self.name(m.group(1), int(m.group(2)), m.group(3)), text or "")

    def note(self, text: str) -> str:
        """Plain text, remembering every entity mentioned so it can be offered as a token."""
        for k, i, _ in TOKEN_RE.findall(text or ""):
            self.seen[f"[[{k}:{i}]]"] = self.name(k, int(i))
        return self.plain(text)


def build_fact_sheet(payload: dict, kind: str, eid: int) -> FactSheet:
    R = _Resolver(payload)
    E = payload["entities"]
    cal = payload["calendar"]
    year = payload["presentYear"]
    facts: list[str] = [f"The present year is {year} {cal}; the world's setting is {payload['setting']['label'].lower()}."]
    ev_by_id = {e["id"]: e for e in E["events"]}

    def add_events(pred, limit=10):
        evs = [e for e in E["events"] if pred(e)]
        evs.sort(key=lambda e: (-e["importance"], -e["year"]))
        for e in sorted(evs[:limit], key=lambda e: e["year"]):
            facts.append(f"{e['year']} {cal}: {R.note(e.get('title', ''))} — {R.note(e.get('summary', ''))}")
            R.seen[f"[[event:{e['id']}]]"] = R.plain(e.get("title", ""))

    if kind == "country":
        c = next(x for x in E["countries"] if x["id"] == eid)
        title = c.get("formal_name", c.get("name", ""))
        facts.append(f"Official name: {title}. Native name: {c.get('endonym', '')}.")
        for section in ("overview", "geography", "economy", "military", "history"):
            if c.get("text", {}).get(section):
                facts.append(R.note(c["text"][section]))
        st = c.get("stats")
        if st:
            facts.append(f"Population {st['population']:,}; area {st['area_km2']:,} km²; stability {st['stability_label']}; "
                         f"currency called the {c.get('currency', '')}.")
        for r in payload["relations"]:
            if eid in (r["a"], r["b"]):
                facts.append(R.note(r.get("summary", "")))
        for t in payload["tensions"]:
            if eid in t.get("countries", []):
                facts.append("Current tension: " + R.note(t.get("text", "")))
        add_events(lambda e: any(p["kind"] == "country" and p["id"] == eid for p in e["participants"]) and e["type"] != "battle")
    elif kind == "settlement":
        s = next(x for x in E["settlements"] if x["id"] == eid)
        title = s.get("name", "")
        for section in ("why", "origin", "development"):
            if s.get("text", {}).get(section):
                facts.append(R.note(s["text"][section]))
        st = s.get("stats", {})
        if st.get("industries"):
            facts.append(f"Industries: {', '.join(st['industries'])}.")
        for lid in s.get("landmarks", []):
            lm = next((l for l in E["landmarks"] if l["id"] == lid), None)
            if lm:
                facts.append(f"Landmark: {R.note(lm.get('name', ''))}, built {lm['built']} {cal}, now {lm['status']}.")
                R.seen[f"[[landmark:{lid}]]"] = R.plain(lm.get("name", ""))
        add_events(lambda e: (e.get("location") or {}).get("kind") == "settlement" and e["location"]["id"] == eid)
    elif kind == "event":
        e = ev_by_id[eid]
        title = R.plain(e.get("title", ""))
        facts.append(f"{e['year']}{'–' + str(e['end_year']) if e.get('end_year') else ''} {cal}: {R.note(e.get('summary', ''))}")
        for c in e.get("causes", []):
            facts.append(f"Cause: {R.note(ev_by_id[c].get('title', ''))} ({ev_by_id[c]['year']} {cal}) — {R.note(ev_by_id[c].get('summary', ''))}")
            R.seen[f"[[event:{c}]]"] = R.plain(ev_by_id[c].get("title", ""))
        for ch in e.get("children", [])[:8]:
            facts.append(f"Part of it: {R.note(ev_by_id[ch].get('title', ''))} ({ev_by_id[ch]['year']} {cal}) — {R.note(ev_by_id[ch].get('summary', ''))}")
            R.seen[f"[[event:{ch}]]"] = R.plain(ev_by_id[ch].get("title", ""))
        later = [x for x in E["events"] if eid in x.get("causes", [])][:5]
        for x in later:
            facts.append(f"Later consequence: {R.note(x.get('title', ''))} ({x['year']} {cal}) — {R.note(x.get('summary', ''))}")
            R.seen[f"[[event:{x['id']}]]"] = R.plain(x.get("title", ""))
    elif kind == "figure":
        f = next(x for x in E["figures"] if x["id"] == eid)
        title = f.get("name", "")
        facts.append(R.note(f.get("text", {}).get("description", "")))
        add_events(lambda e: any(p["kind"] == "figure" and p["id"] == eid for p in e["participants"]))
    elif kind in ("culture", "religion"):
        lst = E["cultures"] if kind == "culture" else E["religions"]
        x = next(v for v in lst if v["id"] == eid)
        title = x.get("name", "")
        facts.append(R.note(x.get("text", {}).get("description", "")))
    else:
        raise LLMError(f"Lore is not available for '{kind}'.")
    R.seen.setdefault(f"[[{kind}:{eid}]]", R.name(kind, eid))
    return FactSheet(kind=kind, entity_id=eid, title=R.plain(title), facts=[f for f in facts if f], entities=dict(R.seen))
