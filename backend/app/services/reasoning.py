"""Rule-based reading of an argument. It spots patterns in wording and says so; it does not judge whether a claim is true."""

import re
from typing import Any

from .common import L
from .taxonomy import norm

_HEDGE = re.compile(r"\b(maybe|perhaps|not sure|unsure|i guess|might|possibly|don.t know|hard to say|peut.etre|pas sur|pas certain|je ne sais|sans doute|il me semble|hesite)\b")
_FIRM = re.compile(r"\b(certain|certainly|definitely|absolutely|convinced|no doubt|obviously|always|never|certainement|absolument|convaincu|aucun doute|evidemment|toujours|jamais)\b")
_ABSOLUTE = re.compile(r"\b(always|never|everyone|everybody|nobody|no one|all people|none|every|toujours|jamais|tout le monde|personne ne|tous les|aucun|aucune)\b")
_BECAUSE = re.compile(r"\b(because|since|given that|as shown by|parce qu(?:e|')?|car|puisqu(?:e|')?|etant donne)", re.I)
_SO = re.compile(r"\b(therefore|thus|hence|so|which means|consequently|donc|par consequent|c.est pourquoi|ainsi)\b", re.I)
_EVIDENCE = re.compile(r"\b(study|studies|data|statistic|measured|experiment|survey|according to|for example|for instance|etude|donnees|statistique|mesure|experience|enquete|selon|par exemple)\b|\d")

_FLAGS: list[tuple[str, re.Pattern[str], str, str]] = [
    ("popularity", re.compile(r"(everyone|everybody|most people) (knows?|thinks?|believes?|agrees?)|tout le monde (sait|pense|croit)|la plupart des gens (pensent|croient)"), "This appeals to how many people agree. What makes them right?", "Ceci s'appuie sur le nombre de gens d'accord. Qu'est-ce qui leur donne raison ?"),
    ("nature", re.compile(r"\b(natural|unnatural|naturel|contre nature|contre.nature)\b"), "This moves from 'natural' to 'good'. Can you defend that step without the word natural?", "Ceci passe de « naturel » à « bon ». Pouvez-vous défendre ce pas sans le mot naturel ?"),
    ("false_dilemma", re.compile(r"\beither\b.*\bor\b|\bsoit\b.*\bsoit\b|only two|deux possibilites|no alternative|pas d.alternative"), "Two options are given. What third option is left out?", "Deux options sont données. Quelle troisième est laissée de côté ?"),
    ("post_hoc", re.compile(r"\b(ever since|since then|right after|depuis que|juste apres)\b.*\b(so|because|caused|donc|cause)\b"), "One thing came after another. What rules out coincidence or a common cause?", "Une chose en suit une autre. Qu'est-ce qui exclut la coïncidence ou une cause commune ?"),
    ("slippery", re.compile(r"(will|would) (inevitably|soon|eventually) (lead|end)|next thing|finira par|menera forcement|bientot on"), "A chain of consequences is predicted. Which step is least certain?", "Une chaîne de conséquences est annoncée. Quelle étape est la moins sûre ?"),
    ("ad_hominem", re.compile(r"\b(idiot|stupid|hypocrite|liars?|naive|imbecile|stupide|menteurs?|naif)\b"), "This is about the people who hold a view. What is wrong with the view?", "Ceci vise les personnes. Qu'est-ce qui ne va pas dans leur thèse ?"),
]


def confidence(text: str) -> str:
    t = norm(text)
    if _HEDGE.search(t):
        return "low"
    return "high" if _FIRM.search(t) else "medium" if len(t.split()) >= 25 else "unstated"


def flags(text: str, lang: str) -> list[dict[str, str]]:
    from ..knowledge.exercises import FALLACIES
    t = norm(text)
    out = [{"key": k, "name": FALLACIES[k][lang == "fr"], "note": L(lang, en, fr)} for k, rx, en, fr in _FLAGS if rx.search(t)]
    if (m := _ABSOLUTE.search(t)) and len(out) < 3:
        w = m.group(0)
        out.append({"key": "absolute", "name": L(lang, "Sweeping claim", "Affirmation sans exception"),
                    "note": L(lang, f"'{w}' allows no exception. Can you think of one?", f"« {w} » n'admet aucune exception. Pouvez-vous en trouver une ?")})
    return out


def structure(text: str) -> dict[str, Any]:
    """Splits a text into what is claimed and what is offered as a reason, using the connecting words the writer chose."""
    claims, reasons = [], []
    for s in re.split(r"(?<=[.!?])\s+|\n+", text.strip()):
        if not s or s.endswith("?"):
            continue
        plain = norm(s)
        if len(plain) != len(s):  # positions would not line up
            (reasons if _BECAUSE.search(plain) else claims).append(s)
        elif m := _BECAUSE.search(plain):
            head, tail = s[:m.start()].strip(" ,;"), s[m.end():].strip(" ,;.'’")
            if head:
                claims.append(head)
            if tail:
                reasons.append(tail)
        elif (m := _SO.search(plain)) and m.start() < len(s) * 0.7:
            head, tail = s[:m.start()].strip(" ,;"), s[m.end():].strip(" ,;")
            if head:
                reasons.append(head)
            claims.append(tail or s)
        else:
            (reasons if claims and _EVIDENCE.search(plain) else claims).append(s)
    return {"claims": claims[:6], "reasons": reasons[:6], "evidence": bool(_EVIDENCE.search(norm(text)))}
