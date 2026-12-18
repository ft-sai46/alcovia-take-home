"""FAQ search: audience filtering, dropping superseded duplicates, simple relevance ranking."""
import math
import re

STOPWORDS = set(
    "a an the is are was were be do does did can could should would will i me my we our you your "
    "how what when where why who which to of in on at for and or it its this that there with about "
    "get got have has".split()
)
SYNONYMS = {  # stemmed query word -> stemmed word used in the FAQ text
    "move": "reschedul", "postpon": "reschedul", "shift": "reschedul", "rebook": "reschedul",
    "teacher": "mentor", "payment": "pay", "paid": "pay", "fee": "pay", "fees": "pay",
    "price": "pay", "cost": "pay", "money": "refund", "holiday": "break", "vacation": "break",
}


def _stem(word):
    for suffix in ("ing", "ed", "es", "s"):
        if len(word) > len(suffix) + 3 and word.endswith(suffix):
            word = word[: -len(suffix)]
            break
    if word.endswith("e") and len(word) > 4:
        word = word[:-1]
    return word


def _tokens(text):
    out = []
    for w in re.findall(r"[a-z0-9]+", (text or "").lower()):
        if w in STOPWORDS:
            continue
        stem = _stem(w)
        out.append(SYNONYMS.get(stem, SYNONYMS.get(w, stem)))
    return out


def _visible_to(faq, role):
    audience = faq.get("audience", "all")
    if audience == "all":
        return True
    if audience == "internal":
        return role == "coach"
    return audience in (role, role + "s")


def _drop_superseded(faqs):
    """Two entries with the same question: keep only the most recently updated one."""
    newest = {}
    for f in faqs:
        key = " ".join(_tokens(f["question"]))
        if key not in newest or f["updated_at"] > newest[key]["updated_at"]:
            newest[key] = f
    return list(newest.values())


def search(all_faqs, role, query, limit=3):
    faqs = _drop_superseded([f for f in all_faqs if _visible_to(f, role)])
    q_tokens = set(_tokens(query))
    if not q_tokens:
        return []
    docs = [(set(_tokens(f["question"] + " " + f.get("category", ""))), set(_tokens(f["answer"]))) for f in faqs]
    n = len(docs)

    def idf(tok):
        df = sum(1 for q, a in docs if tok in q or tok in a)
        return math.log(1 + n / (1 + df))

    scored = []
    for faq, (q_set, a_set) in zip(faqs, docs):
        in_question = [t for t in q_tokens if t in q_set]
        in_answer = [t for t in q_tokens if t not in q_set and t in a_set]
        if not in_question and len(in_answer) < 2:
            continue  # too weak: better to return nothing than a near-miss
        score = sum(3 * idf(t) for t in in_question) + sum(idf(t) for t in in_answer)
        scored.append((score, faq["updated_at"], faq))
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    if not scored:
        return []
    cutoff = scored[0][0] * 0.65
    return [f for s, _, f in scored[:limit] if s >= cutoff]
