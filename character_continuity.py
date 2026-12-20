"""Owner-curated persistent curiosity cards; no autonomous or fabricated progress."""
from __future__ import annotations
import json
import os
import re
import stat
from pathlib import Path
from typing import Any

MAX_CONTINUITY_FILE_BYTES = 64 * 1024


def _contains_phrase(tokens: list[str], phrase: str) -> bool:
    """Match a whole word or contiguous phrase, never an arbitrary substring."""
    wanted = re.findall(r"[a-z0-9]+", phrase.casefold())
    if not wanted or len(wanted) > len(tokens):
        return False
    width = len(wanted)
    return any(tokens[index:index + width] == wanted for index in range(len(tokens) - width + 1))


def read_curiosity_store_file(path: str | Path) -> dict[str, list[dict[str, Any]]]:
    """Read a bounded regular JSON file without following a symlink."""
    target = Path(path)
    try:
        descriptor = os.open(\n            target,\n            os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)\n            | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0),\n        )
    except FileNotFoundError:
        return {"interests": []}
    except OSError as exc:
        raise ValueError("Curiosity store must be a regular, non-symlink file.") from exc
    with os.fdopen(descriptor, "rb") as handle:
        metadata = os.fstat(handle.fileno())
        if not stat.S_ISREG(metadata.st_mode):
            raise ValueError("Curiosity store must be a regular, non-symlink file.")
        if metadata.st_size > MAX_CONTINUITY_FILE_BYTES:
            raise ValueError("Curiosity store exceeds the maximum supported file size.")
        raw_bytes = handle.read(MAX_CONTINUITY_FILE_BYTES + 1)
    if len(raw_bytes) > MAX_CONTINUITY_FILE_BYTES:
        raise ValueError("Curiosity store exceeds the maximum supported file size.")
    try:
        raw = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("Curiosity store must contain UTF-8 JSON.") from exc
    return validate_curiosity_store(raw)


def validate_curiosity_store(raw: str) -> dict[str, list[dict[str, Any]]]:
    try: value = json.loads(raw)
    except (ValueError, TypeError) as exc: raise ValueError("Curiosity store must be valid JSON.") from exc
    if not isinstance(value, dict) or set(value) != {"interests"} or not isinstance(value["interests"], list) or len(value["interests"]) > 20:
        raise ValueError('Store must contain exactly an "interests" list with at most 20 cards.')
    cleaned=[]; seen=set()
    for item in value["interests"]:
        if not isinstance(item,dict) or set(item) != {"id","topic","notes","keywords","active"}:
            raise ValueError("Each card needs id, topic, notes, keywords and active.")
        ident,topic,notes,keywords,active=(item[k] for k in ("id","topic","notes","keywords","active"))
        if not isinstance(ident,str) or not re.fullmatch(r"[a-z0-9_-]{1,32}",ident) or ident in seen: raise ValueError("Interest IDs must be unique short slugs.")
        if not isinstance(topic,str) or not topic.strip() or len(topic)>80: raise ValueError("Interest topic must be 1–80 characters.")
        if not isinstance(notes,str) or not notes.strip() or len(notes)>300: raise ValueError("Interest notes must be 1–300 characters.")
        if not isinstance(keywords,list) or not 1<=len(keywords)<=15 or any(not isinstance(k,str) or not k.strip() or len(k)>40 for k in keywords): raise ValueError("Each interest needs 1–15 short keywords.")
        if not isinstance(active,bool): raise ValueError("active must be boolean.")
        for text in [topic,notes,*keywords]:
            if re.search(r"(?:[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}|https?://|www\.)", text, re.I):
                raise ValueError("Do not store contact details or links in curiosity cards.")
            if re.search(
                r"\b(?:password|passphrase|secret|api key|access token|refresh token|oauth|bearer|"
                r"phone number|mobile number|street address|home address|email address|"
                r"diagnosis|medical condition|medication|disability|religion|religious|"
                r"race|ethnicity|sexual orientation|gender identity|political party|voting|"
                r"union membership|immigration status|criminal record|bank account|credit card|"
                r"social security|national id)\b",
                text, re.I,
            ):
                raise ValueError("Do not store credentials, contact details or sensitive personal data in curiosity cards.")
            if len(re.sub(r"\D", "", text)) >= 8:
                raise ValueError("Do not store long numeric identifiers in curiosity cards.")
        seen.add(ident); cleaned.append({"id":ident,"topic":topic.strip(),"notes":notes.strip(),"keywords":list(dict.fromkeys(k.strip().casefold() for k in keywords)),"active":active})
    return {"interests":cleaned}

def load_curiosity_context(raw: str | dict[str, Any], message: str) -> str:
    try:
        store = validate_curiosity_store(json.dumps(raw, ensure_ascii=False)) if isinstance(raw, dict) else validate_curiosity_store(raw)
        cards = store["interests"]
    except (ValueError, TypeError):
        return ""
    tokens=re.findall(r"[a-z0-9]+",str(message or "").casefold())
    scored=[]
    for card in cards:
        if not card["active"]: continue
        hits=sum(1 for keyword in card["keywords"] if _contains_phrase(tokens, keyword))
        # A complete topic phrase is a strong standalone match. Otherwise,
        # require two distinct whole-word/phrase keyword signals; substrings
        # such as "art" inside "party" must never wake an unrelated card.
        topic_hit=_contains_phrase(tokens, card["topic"])
        score=hits+(2 if topic_hit else 0)
        if score>=2: scored.append((score,card))
    if not scored:return ""
    scored.sort(key=lambda pair:(-pair[0],pair[1]["id"]))
    selected=[card for _,card in scored[:2]]
    return ("Owner-curated ongoing curiosity (persistent notes, not autonomous research): "
            "These are interests the operator explicitly supplied. Connect them only if relevant. "
            "Never claim to have investigated, made progress, or worked between streams; say only "
            "that the topic remains interesting or ask a grounded follow-up. Cards: "
            +json.dumps([{"topic":c["topic"],"notes":c["notes"]} for c in selected],ensure_ascii=False))
