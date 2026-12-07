"""Owner-curated persistent curiosity cards; no autonomous or fabricated progress."""
from __future__ import annotations
import json
import re
from typing import Any

STOP = {"the","and","for","that","this","with","from","you","your","are","was","have","about","what","when","where","how","why","but","not","into","our","they","them","his","her","can","could","would","should","did","does","been","being"}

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
            if re.search(r"(?:[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}|https?://|password|passphrase|secret|phone number|home address)",text,re.I): raise ValueError("Do not store contact details, links or secrets in curiosity cards.")
        seen.add(ident); cleaned.append({"id":ident,"topic":topic.strip(),"notes":notes.strip(),"keywords":list(dict.fromkeys(k.strip().casefold() for k in keywords)),"active":active})
    return {"interests":cleaned}

def load_curiosity_context(raw: str, message: str) -> str:
    try: cards=validate_curiosity_store(raw)["interests"]
    except ValueError: return ""
    text=str(message or "").casefold()
    words=set(re.findall(r"[a-z0-9]{3,}",text))-STOP
    scored=[]
    for card in cards:
        if not card["active"]: continue
        hits=sum(1 for keyword in card["keywords"] if keyword in text or (len(keyword)>3 and keyword in words))
        # One exact topic/keyword plus at least one separate signal avoids
        # resurfacing a long-term interest on a merely generic word.
        topic_hit=card["topic"].casefold() in text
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
