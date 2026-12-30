"""Pattern detection and the written summary. Every sentence carries the calculation and the transactions behind it."""

from collections import defaultdict
from datetime import date, timedelta
from math import ceil
from statistics import median
from typing import Any

from .common import ESTIMATE, PROJECTION, RECORDED, L, add_months, eur, month_start, pct
from .ledger import Ledger, Tx


def _item(id_: str, tone: str, title: str, body: str, calc: str, txs: list[Tx] | None = None,
          kind: str = RECORDED, weight: float = 0) -> dict[str, Any]:
    return {"id": id_, "tone": tone, "title": title, "body": body, "calc": calc, "kind": kind, "weight": round(weight, 2),
            "transaction_ids": [t.id for t in (txs or [])][:60]}


def compare_window(today: date) -> tuple[date, date, date, date]:
    """This month so far against the same number of days last month."""
    s = month_start(today)
    p = add_months(s, -1)
    n = (today - s).days + 1
    return s, today + timedelta(days=1), p, min(p + timedelta(days=n), s)


def build(ledger: Ledger, recurring: list[dict[str, Any]], goals: list[dict[str, Any]], today: date, lang: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    months = ledger.monthly(today, 12)
    if not ledger.tx:
        return out
    names = {k: (c.name_fr if lang == "fr" else c.name_en) for k, c in ledger.cats.items()}
    names["uncategorised"] = L(lang, "Uncategorised", "Sans catégorie")

    # 1. Last complete month against the one before
    if len(months) >= 2:
        a, b = months[-2], months[-1]
        if a["expense"] > 0:
            ch = b["expense"] / a["expense"] - 1
            ca = ledger.by_category(a["month"], add_months(a["month"], 1))
            cb = ledger.by_category(b["month"], add_months(b["month"], 1))
            diffs = {k: cb.get(k, 0) - ca.get(k, 0) for k in set(ca) | set(cb)}
            top = (max if ch > 0 else min)(diffs, key=lambda k: diffs[k]) if diffs else None
            if abs(ch) >= 0.05 and top:
                up = ch > 0
                txs = [t for t in ledger.between(b["month"], add_months(b["month"], 1)) if t.cat_key == top]
                out.append(_item(
                    "month_change", "watch" if up else "good",
                    L(lang, f"Spending {'rose' if up else 'fell'} {pct(abs(ch))} in {b['month']:%B}",
                      f"Dépenses en {'hausse' if up else 'baisse'} de {pct(abs(ch))} en {_mfr(b['month'])}"),
                    L(lang, f"You spent {eur(b['expense'], lang)} against {eur(a['expense'], lang)} the month before. The largest "
                            f"contributor was {names[top].lower()}, {eur(abs(diffs[top]), lang)} {'higher' if diffs[top] > 0 else 'lower'}.",
                      f"Vous avez dépensé {eur(b['expense'], lang)} contre {eur(a['expense'], lang)} le mois précédent. Principale "
                      f"contribution : {names[top].lower()}, {eur(abs(diffs[top]), lang)} de {'plus' if diffs[top] > 0 else 'moins'}."),
                    f"{b['expense']:.2f} ÷ {a['expense']:.2f} − 1 = {ch:.4f}", txs, weight=abs(b["expense"] - a["expense"])))

    # 2. Category trend: last three full months against the three before
    if len(months) >= 6:
        m = [x["month"] for x in months]
        early = ledger.by_category(m[-6], m[-3])
        late = ledger.by_category(m[-3], add_months(m[-1], 1))
        for k, v in late.items():
            old = early.get(k, 0)
            if old >= 90 and v - old >= 60 and v / old - 1 >= 0.2 and k not in {"taxes", "travel"}:
                ch = v / old - 1
                txs = [t for t in ledger.between(m[-3], add_months(m[-1], 1)) if t.cat_key == k]
                out.append(_item(
                    f"trend_{k}", "watch", L(lang, f"{names[k]}: up {pct(ch)} over three months", f"{names[k]} : +{pct(ch)} en trois mois"),
                    L(lang, f"{eur(v, lang)} over the last three full months, {eur(old, lang)} over the three before. That is "
                            f"{eur((v - old) / 3, lang)} more per month. Whether that matters depends on what you want from this budget.",
                      f"{eur(v, lang)} sur les trois derniers mois complets, {eur(old, lang)} sur les trois précédents, soit "
                      f"{eur((v - old) / 3, lang)} de plus par mois. À vous de juger si c'est voulu."),
                    f"{v:.2f} ÷ {old:.2f} − 1 = {ch:.4f}", txs, weight=(v - old) / 3))
        # Lifestyle inflation: discretionary share of income
        e, late3 = months[-6:-3], months[-3:]
        inc_e, inc_l = sum(x["income"] for x in e), sum(x["income"] for x in late3)
        net_e, net_l = sum(x["net"] for x in e) / 3, sum(x["net"] for x in late3) / 3
        if inc_e and inc_l:
            d_e, d_l = sum(x["discretionary"] for x in e) / inc_e, sum(x["discretionary"] for x in late3) / inc_l
            if inc_l > inc_e * 1.03 and d_l > d_e + 0.03:
                out.append(_item(
                    "lifestyle", "watch", L(lang, "Lifestyle is growing faster than income", "Le train de vie progresse plus vite que les revenus"),
                    L(lang, f"Discretionary spending took {pct(d_l)} of income over the last three months, up from {pct(d_e)}, while income rose {pct(inc_l / inc_e - 1)}.",
                      f"Les dépenses non essentielles ont absorbé {pct(d_l)} des revenus sur trois mois, contre {pct(d_e)} auparavant, alors que les revenus ont augmenté de {pct(inc_l / inc_e - 1)}."),
                    f"{d_l:.4f} − {d_e:.4f}", weight=(d_l - d_e) * inc_l / 3))
            elif abs(inc_l / inc_e - 1) < 0.05 and net_l < net_e - 50:
                out.append(_item(
                    "savings_down", "watch", L(lang, "Savings are down although income is stable", "L'épargne baisse alors que les revenus sont stables"),
                    L(lang, f"You kept {eur(net_l, lang)} per month over the last three months, against {eur(net_e, lang)} before.",
                      f"Vous avez conservé {eur(net_l, lang)} par mois sur trois mois, contre {eur(net_e, lang)} auparavant."),
                    f"{net_l:.2f} − {net_e:.2f} = {net_l - net_e:.2f}", weight=net_e - net_l))
            elif net_l > net_e + 50:
                out.append(_item(
                    "savings_up", "good", L(lang, "You are saving more", "Vous épargnez davantage"),
                    L(lang, f"You kept {eur(net_l, lang)} per month over the last three months, against {eur(net_e, lang)} before.",
                      f"Vous avez conservé {eur(net_l, lang)} par mois sur trois mois, contre {eur(net_e, lang)} auparavant."),
                    f"{net_l:.2f} − {net_e:.2f} = {net_l - net_e:.2f}", weight=net_l - net_e))

    # 3. Unusual single transactions, judged against the same category (median + MAD)
    recent = today - timedelta(days=45)
    bycat: dict[str, list[Tx]] = defaultdict(list)
    repeating = {i for r in recurring for i in r["transaction_ids"]}
    for t in ledger.tx:
        if t.kind == "expense" and t.amount < 0:
            bycat[t.cat_key].append(t)
    for k, txs in bycat.items():
        vals = [-t.amount for t in txs]
        if len(vals) < 8:
            continue
        med = median(vals)
        mad = median([abs(v - med) for v in vals]) or med * 0.1
        limit = med + 6 * 1.4826 * mad
        for t in txs:
            if t.date >= recent and -t.amount > max(limit, 60) and t.id not in repeating:
                out.append(_item(
                    f"unusual_{t.id}", "watch", L(lang, f"Unusual payment: {t.merchant or t.description}, {eur(-t.amount, lang)}",
                                                  f"Paiement inhabituel : {t.merchant or t.description}, {eur(-t.amount, lang)}"),
                    L(lang, f"Your typical {names[k].lower()} payment is {eur(med, lang)}. This one is {-t.amount / med:.0f} times that. Check that you recognise it.",
                      f"Votre paiement habituel en {names[k].lower()} est de {eur(med, lang)}. Celui-ci représente {-t.amount / med:.0f} fois ce montant. Vérifiez que vous le reconnaissez."),
                    f"threshold = median {med:.2f} + 6 × 1.4826 × MAD {mad:.2f} = {limit:.2f}", [t], weight=-t.amount - med))

    # 4. Cash
    if len(months) >= 4:
        cash = [ledger.by_category(x["month"], add_months(x["month"], 1)).get("cash", 0) for x in months]
        base = sum(cash[:-1]) / len(cash[:-1])
        if cash[-1] > 100 and cash[-1] > 2 * max(base, 40):
            mm = months[-1]["month"]
            out.append(_item("cash", "watch", L(lang, "Cash withdrawals were unusually high", "Retraits d'espèces inhabituellement élevés"),
                             L(lang, f"{eur(cash[-1], lang)} last month against an average of {eur(base, lang)}. Cash spending cannot be analysed further.",
                               f"{eur(cash[-1], lang)} le mois dernier contre {eur(base, lang)} en moyenne. Les dépenses en espèces ne peuvent pas être analysées."),
                             f"{cash[-1]:.2f} vs mean {base:.2f}", [t for t in ledger.between(mm, add_months(mm, 1)) if t.cat_key == "cash"], weight=cash[-1] - base))

    # 5. Recurring costs
    active = [r for r in recurring if r["active"] and r["direction"] == "out"]
    for r in active:
        pc = r["price_change"]
        if pc and pc["pct"] > 0.01 and date.fromisoformat(pc["since"]) > today - timedelta(days=200):
            per = r["annual"] / r["amount"] if r["amount"] else 12
            out.append(_item(f"price_{r['key']}", "watch", L(lang, f"{r['name']} went up {pct(pc['pct'])}", f"{r['name']} a augmenté de {pct(pc['pct'])}"),
                             L(lang, f"From {eur(pc['from'], lang, True)} to {eur(pc['to'], lang, True)} since {pc['since']}, which is {eur((pc['to'] - pc['from']) * per, lang)} more per year.",
                               f"De {eur(pc['from'], lang, True)} à {eur(pc['to'], lang, True)} depuis le {pc['since']}, soit {eur((pc['to'] - pc['from']) * per, lang)} de plus par an."),
                             f"{pc['to']:.2f} ÷ {pc['from']:.2f} − 1 = {pc['pct']:.4f}", [t for t in ledger.tx if t.id in r["transaction_ids"]],
                             weight=(pc["to"] - pc["from"]) * per / 12))
    avg = ledger.averages(today)
    rec_m = sum(r["monthly"] for r in active)
    if avg["income"] > 0 and rec_m:
        share = rec_m / avg["income"]
        if share >= 0.35:
            out.append(_item("recurring_share", "risk" if share > 0.6 else "note",
                             L(lang, f"Recurring payments take {pct(share)} of your income", f"Les paiements récurrents absorbent {pct(share)} de vos revenus"),
                             L(lang, f"{len(active)} payments add up to {eur(rec_m, lang)} per month against an average income of {eur(avg['income'], lang)}.",
                               f"{len(active)} paiements totalisent {eur(rec_m, lang)} par mois pour un revenu moyen de {eur(avg['income'], lang)}."),
                             f"{rec_m:.2f} ÷ {avg['income']:.2f} = {share:.4f}", weight=rec_m * 0.1))
    subs = [r for r in active if r["category"] in {"subscriptions", "sport"}]
    if len(subs) >= 2:
        total = sum(r["annual"] for r in subs)
        out.append(_item("subs_total", "note", L(lang, f"Subscriptions cost {eur(total, lang)} per year", f"Vos abonnements coûtent {eur(total, lang)} par an"),
                         L(lang, f"{', '.join(r['name'] for r in subs[:5])}. Cancelling the ones you no longer use is the simplest saving available.",
                           f"{', '.join(r['name'] for r in subs[:5])}. Résilier ceux que vous n'utilisez plus est l'économie la plus simple."),
                         " + ".join(f"{r['annual']:.2f}" for r in subs), [t for r in subs for t in ledger.tx if t.id in r["transaction_ids"][-1:]], ESTIMATE, total / 24))

    # 6. Buffer
    liquid = ledger.balances(today)["liquid"]
    if avg["months"] and avg["essential"] > 0:
        cover = liquid / avg["essential"]
        if cover < 3:
            out.append(_item("buffer", "risk", L(lang, f"Your buffer covers {max(cover, 0):.1f} months of essentials".replace(".", ","), f"Votre réserve couvre {max(cover, 0):.1f} mois de dépenses essentielles".replace(".", ",")),
                             L(lang, f"{eur(liquid, lang)} available against {eur(avg['essential'], lang)} of essential spending per month. Three months is a common minimum, more if your income is irregular.",
                               f"{eur(liquid, lang)} disponibles pour {eur(avg['essential'], lang)} de dépenses essentielles par mois. Trois mois constituent un minimum courant, davantage si vos revenus sont irréguliers."),
                             f"{liquid:.2f} ÷ {avg['essential']:.2f} = {cover:.2f}", kind=ESTIMATE, weight=(3 - cover) * avg["essential"] / 6))
        elif cover >= 6:
            out.append(_item("buffer", "good", L(lang, f"Your buffer covers {cover:.0f} months of essentials", f"Votre réserve couvre {cover:.0f} mois de dépenses essentielles"),
                             L(lang, f"{eur(liquid, lang)} available against {eur(avg['essential'], lang)} of essential spending per month.",
                               f"{eur(liquid, lang)} disponibles pour {eur(avg['essential'], lang)} de dépenses essentielles par mois."),
                             f"{liquid:.2f} ÷ {avg['essential']:.2f} = {cover:.2f}", kind=ESTIMATE, weight=20))
    if avg["months"] and avg["net"] < 0:
        out.append(_item("deficit", "risk", L(lang, "You spend more than you earn", "Vous dépensez plus que vous ne gagnez"),
                         L(lang, f"On average {eur(-avg['net'], lang)} more goes out than comes in each month, over {avg['months']} full months.",
                           f"En moyenne, {eur(-avg['net'], lang)} de plus sortent chaque mois, sur {avg['months']} mois complets."),
                         f"{avg['income']:.2f} − {avg['expense']:.2f} = {avg['net']:.2f}", weight=-avg["net"] * 3))

    # 7. First goal at the pace actually observed
    g = next((x for x in sorted(goals, key=lambda x: x["priority"]) if x["status"] == "active" and x["remaining"] > 0), None)
    if g and avg["net"] > 0:
        n = ceil(g["remaining"] / avg["net"])
        out.append(_item("goal_pace", "note", L(lang, f"{g['name']}: about {n} months at your current pace", f"{g['name']} : environ {n} mois à votre rythme actuel"),
                         L(lang, f"{eur(g['remaining'], lang)} remain. You save {eur(avg['net'], lang)} per month on average. This assumes everything you save goes to this goal.",
                           f"Il reste {eur(g['remaining'], lang)}. Vous épargnez {eur(avg['net'], lang)} par mois en moyenne. Hypothèse : toute l'épargne va à cet objectif."),
                         f"{g['remaining']:.2f} ÷ {avg['net']:.2f} = {g['remaining'] / avg['net']:.1f}", kind=PROJECTION, weight=60))
    # 8. Data gaps are findings too
    unc = [t for t in ledger.tx if t.cat_key in ("other_expense", "uncategorised") and t.date >= today - timedelta(days=92) and t.kind == "expense"]
    total = -sum(t.amount for t in unc)
    if len(unc) >= 5 and total > 100:
        out.append(_item("uncategorised", "note", L(lang, f"{len(unc)} recent expenses have no real category", f"{len(unc)} dépenses récentes sans vraie catégorie"),
                         L(lang, f"They total {eur(total, lang)}. Sorting them makes every figure on this page more accurate.",
                           f"Elles totalisent {eur(total, lang)}. Les classer rend chaque chiffre de cette page plus juste."),
                         f"{len(unc)} rows, {total:.2f}", unc, weight=30))
    if ledger.missing:
        cur = ", ".join(f"{n} {c}" for c, n in ledger.missing.items())
        out.append(_item("fx_missing", "risk", L(lang, "Some foreign-currency transactions are not counted", "Certaines opérations en devises ne sont pas comptées"),
                         L(lang, f"No exchange rate is stored for: {cur}. Refresh the indicators in Economic intelligence.",
                           f"Aucun taux de change enregistré pour : {cur}. Actualisez les indicateurs dans Intelligence économique."), cur, weight=1000))
    order = {"risk": 0, "watch": 1, "good": 2, "note": 3}
    return sorted(out, key=lambda i: (order[i["tone"]], -i["weight"]))


def seasonality(ledger: Ledger, today: date) -> dict[str, Any] | None:
    """Only offered with at least 24 full months; one year cannot show a season."""
    rows = ledger.monthly(today, 60)
    if len(rows) < 24:
        return None
    mean = sum(r["expense"] for r in rows) / len(rows)
    by: dict[int, list[float]] = defaultdict(list)
    for r in rows:
        by[r["month"].month].append(r["expense"])
    return {"months": len(rows), "index": {m: round(sum(v) / len(v) / mean, 3) for m, v in sorted(by.items())}}


_FR = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def _mfr(d: date) -> str:
    return _FR[d.month - 1]
