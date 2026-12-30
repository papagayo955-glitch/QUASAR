"""Connects a development to one person's finances.

Rule-based and inspectable: a topic opens known economic channels; the person's own ledger supplies the size of their exposure.
Relevance measures exposure, not the probability of harm.
"""

from datetime import date
from typing import Any

from .common import L, eur
from .ledger import Ledger

# topic: (why, indicators, income, expenses, purchasing power, employment, savings/goals, monitor), each (en, fr)
T: dict[str, dict[str, tuple[str, str] | list[str]]] = {
    "inflation": {
        "why": ("Consumer prices decide how much your income really buys.", "Les prix à la consommation déterminent ce que votre revenu permet réellement d'acheter."),
        "indicators": ["hicp_fr", "hicp_ea", "hicp_fr_food"],
        "income": ("The French minimum wage is indexed to inflation. Other pay follows only if it is negotiated.", "Le Smic est indexé sur l'inflation. Les autres salaires ne suivent que s'ils sont négociés."),
        "expenses": ("Variable spending reacts first; rent follows later through the annual index.", "Les dépenses variables réagissent en premier ; le loyer suit plus tard via l'indice annuel."),
        "power": ("If prices rise faster than your net income, you can buy less with the same pay.", "Si les prix montent plus vite que votre revenu net, votre pouvoir d'achat recule."),
        "employment": ("No direct effect. Persistent inflation can lead to higher rates, which slow hiring.", "Pas d'effet direct. Une inflation durable peut entraîner une hausse des taux, qui freine l'embauche."),
        "savings": ("Cash loses value at the inflation rate minus the interest it earns.", "L'épargne liquide perd de la valeur au rythme de l'inflation moins les intérêts perçus."),
        "monitor": ("The next monthly price release, and food and energy separately.", "La prochaine publication mensuelle des prix, et séparément l'alimentation et l'énergie.")},
    "rates": {
        "why": ("Policy rates influence borrowing costs and savings returns, with delays that depend on the product.", "Les taux directeurs influencent le coût du crédit et la rémunération de l'épargne, avec des délais variables selon le produit."),
        "indicators": ["ecb_deposit", "ecb_refi", "hicp_ea"],
        "income": ("No direct effect on pay.", "Pas d'effet direct sur les revenus du travail."),
        "expenses": ("New and variable-rate loans may change. Existing fixed-rate loans do not.", "Les nouveaux crédits et ceux à taux variable peuvent évoluer. Les crédits à taux fixe en cours ne changent pas."),
        "power": ("Indirect: rates act on inflation over one to two years.", "Indirect : les taux agissent sur l'inflation à un horizon d'un à deux ans."),
        "employment": ("Higher rates tend to slow activity and hiring; lower rates tend to support them. The effect is gradual.", "Des taux plus élevés tendent à freiner l'activité et l'embauche, des taux plus bas à les soutenir. L'effet est progressif."),
        "savings": ("Regulated accounts such as the Livret A are set by the French state on fixed dates, not by each ECB decision.", "Le taux du Livret A est fixé par l'État à dates fixes, pas à chaque décision de la BCE."),
        "monitor": ("The next governing council decision and quoted mortgage rates.", "La prochaine décision du Conseil des gouverneurs et les taux immobiliers affichés.")},
    "employment": {
        "why": ("Your income depends on work, so the labour market sets both your risk and your bargaining power.", "Votre revenu dépend du travail : le marché de l'emploi détermine votre risque et votre pouvoir de négociation."),
        "indicators": ["unemployment_fr", "gdp_fr"],
        "income": ("A weaker market makes raises harder to obtain; a tight one helps you negotiate.", "Un marché plus faible rend les augmentations plus difficiles ; un marché tendu aide à négocier."),
        "expenses": ("No direct effect.", "Pas d'effet direct."),
        "power": ("Depends on whether pay keeps up with prices.", "Dépend de l'évolution des salaires par rapport aux prix."),
        "employment": ("Direct. The effect depends on your sector and type of contract.", "Direct. L'effet dépend de votre secteur et de votre type de contrat."),
        "savings": ("A larger buffer matters more when job risk rises.", "Une réserve plus importante compte davantage quand le risque d'emploi augmente."),
        "monitor": ("Unemployment figures and hiring in your own field.", "Les chiffres du chômage et les recrutements dans votre domaine.")},
    "housing": {
        "why": ("Housing is usually the largest commitment in a household budget.", "Le logement est en général le premier engagement d'un budget."),
        "indicators": ["hicp_fr_rent", "hpi_fr", "ecb_deposit"],
        "income": ("No direct effect.", "Pas d'effet direct."),
        "expenses": ("For tenants, a sitting rent can rise once a year within the official index if the lease allows it.", "Pour un locataire, le loyer peut être révisé une fois par an dans la limite de l'indice officiel si le bail le prévoit."),
        "power": ("A higher rent reduces everything else you can afford.", "Un loyer plus élevé réduit tout le reste."),
        "employment": ("Local housing costs can limit where you can take a job.", "Le coût du logement local peut limiter les endroits où accepter un poste."),
        "savings": ("Affects deposits and any plan to move or buy.", "Affecte l'apport et tout projet de déménagement ou d'achat."),
        "monitor": ("The rent reference index (IRL) and rent rules in your city.", "L'indice de référence des loyers (IRL) et l'encadrement dans votre ville.")},
    "energy": {
        "why": ("Energy reaches your bills directly, and other prices indirectly.", "L'énergie touche directement vos factures, et indirectement les autres prix."),
        "indicators": ["hicp_fr_energy", "hicp_fr"],
        "income": ("No direct effect.", "Pas d'effet direct."),
        "expenses": ("Regulated tariffs change on set dates; market contracts depend on their terms.", "Les tarifs réglementés changent à dates fixes ; les offres de marché dépendent de leur contrat."),
        "power": ("Energy is hard to cut quickly, so increases squeeze other spending.", "L'énergie est difficile à réduire rapidement : une hausse comprime les autres dépenses."),
        "employment": ("Energy-intensive industries are the most exposed.", "Les industries énergivores sont les plus exposées."),
        "savings": ("Small unless your heating costs are high.", "Faible, sauf si votre chauffage est coûteux."),
        "monitor": ("The next regulated tariff date and your contract type.", "La prochaine révision tarifaire et votre type de contrat.")},
    "oil": {
        "why": ("Crude oil feeds into fuel within weeks, and into transport and goods later.", "Le pétrole se répercute en quelques semaines sur les carburants, puis sur les transports et les biens."),
        "indicators": ["hicp_fr_energy", "fx_usd"],
        "income": ("No direct effect.", "Pas d'effet direct."),
        "expenses": ("Mostly fuel, flights and delivery. Oil is priced in dollars, so the euro matters too.", "Surtout carburant, avion et livraison. Le pétrole est coté en dollars, donc l'euro compte aussi."),
        "power": ("Larger if you drive every day.", "Plus fort si vous conduisez tous les jours."),
        "employment": ("Transport and industry are the most exposed.", "Transports et industrie sont les plus exposés."),
        "savings": ("Usually small.", "Généralement faible."),
        "monitor": ("Pump prices and the euro against the dollar.", "Les prix à la pompe et l'euro face au dollar.")},
    "currency": {
        "why": ("Exchange rates change what foreign goods, travel and foreign-currency payments cost you.", "Les taux de change modifient le coût des biens importés, des voyages et des paiements en devises."),
        "indicators": ["fx_usd", "fx_gbp", "fx_chf"],
        "income": ("Only if you are paid in another currency.", "Seulement si vous êtes payé dans une autre devise."),
        "expenses": ("Imports, travel outside the euro area and services billed in dollars.", "Importations, voyages hors zone euro et services facturés en dollars."),
        "power": ("A weaker euro makes imports dearer over the following months.", "Un euro plus faible renchérit les importations dans les mois suivants."),
        "employment": ("Exporters gain from a weaker euro, importers lose.", "Un euro faible aide les exportateurs et pénalise les importateurs."),
        "savings": ("Matters for travel goals and investments outside the euro.", "Compte pour les projets de voyage et les placements hors euro."),
        "monitor": ("The ECB daily reference rate.", "Le taux de référence quotidien de la BCE.")},
    "trade": {
        "why": ("Tariffs and supply disruption can raise the price of goods and unsettle exporting employers.", "Droits de douane et perturbations peuvent renchérir les biens et fragiliser les employeurs exportateurs."),
        "indicators": ["gdp_ea", "fx_usd", "hicp_ea"],
        "income": ("Indirect, through your employer.", "Indirect, via votre employeur."),
        "expenses": ("Electronics, cars and other imported goods first.", "D'abord l'électronique, l'automobile et les autres biens importés."),
        "power": ("Gradual and partial: companies absorb part of the cost.", "Progressif et partiel : les entreprises absorbent une partie du coût."),
        "employment": ("Depends on how much your sector exports.", "Dépend de la part exportatrice de votre secteur."),
        "savings": ("Mostly through market movements if you invest.", "Surtout via les marchés si vous investissez."),
        "monitor": ("Whether measures are announced, adopted or already applied.", "Si les mesures sont annoncées, adoptées ou déjà appliquées.")},
    "taxes": {
        "why": ("Tax and benefit rules change your take-home pay directly.", "Les règles fiscales et sociales modifient directement votre revenu disponible."),
        "indicators": ["gdp_fr"],
        "income": ("Check whether the measure is adopted, who it covers and from when.", "Vérifiez si la mesure est adoptée, qui est concerné et à partir de quand."),
        "expenses": ("VAT and local charges affect prices directly.", "La TVA et les taxes locales agissent directement sur les prix."),
        "power": ("Direct if your bracket, contributions or benefits change.", "Direct si votre tranche, vos cotisations ou vos aides changent."),
        "employment": ("Employer contributions influence hiring.", "Les cotisations patronales influencent l'embauche."),
        "savings": ("Tax on savings income changes what you keep.", "La fiscalité de l'épargne modifie ce que vous conservez."),
        "monitor": ("The final text in the Journal officiel, not the first announcement.", "Le texte définitif au Journal officiel, pas la première annonce.")},
    "markets": {
        "why": ("Market moves matter mainly if you hold investments.", "Les mouvements de marché comptent surtout si vous détenez des placements."),
        "indicators": ["ecb_deposit"],
        "income": ("No direct effect.", "Pas d'effet direct."), "expenses": ("No direct effect.", "Pas d'effet direct."),
        "power": ("No direct effect.", "Pas d'effet direct."),
        "employment": ("Only through a prolonged downturn.", "Seulement en cas de baisse prolongée."),
        "savings": ("Affects invested savings, not regulated accounts.", "Affecte l'épargne investie, pas les livrets réglementés."),
        "monitor": ("Your own horizon. Money needed within a few years is the most exposed.", "Votre propre horizon. L'argent nécessaire d'ici quelques années est le plus exposé.")},
    "food": {
        "why": ("Groceries are bought every week, so changes are felt quickly.", "Les courses sont hebdomadaires : les variations se ressentent vite."),
        "indicators": ["hicp_fr_food"],
        "income": ("No direct effect.", "Pas d'effet direct."),
        "expenses": ("Farm prices are only part of shelf prices, so pass-through is partial.", "Les prix agricoles ne sont qu'une partie du prix en rayon : la répercussion est partielle."),
        "power": ("Stronger when food takes a large share of the budget.", "Plus fort quand l'alimentation pèse lourd dans le budget."),
        "employment": ("Limited to farming, food and retail.", "Limité à l'agriculture, l'alimentaire et la distribution."),
        "savings": ("Usually small.", "Généralement faible."),
        "monitor": ("Food inflation in the monthly release.", "L'inflation alimentaire dans la publication mensuelle.")},
    "ai_work": {
        "why": ("Automation changes tasks within jobs before it changes the number of jobs.", "L'automatisation modifie les tâches au sein des métiers avant d'en modifier le nombre."),
        "indicators": ["unemployment_fr"],
        "income": ("Depends on whether your tasks are supported or replaced. Evidence is still limited.", "Dépend de si vos tâches sont assistées ou remplacées. Les preuves restent limitées."),
        "expenses": ("No direct effect.", "Pas d'effet direct."), "power": ("No direct effect.", "Pas d'effet direct."),
        "employment": ("Uncertain, and different across occupations.", "Incertain et variable selon les métiers."),
        "savings": ("Can justify a training or career-change goal.", "Peut justifier un objectif de formation ou de reconversion."),
        "monitor": ("Published studies on your occupation rather than company announcements.", "Les études publiées sur votre métier plutôt que les annonces d'entreprises.")},
}


def exposures(ledger: Ledger, profile: dict[str, Any], goals: list[dict[str, Any]], today: date) -> dict[str, Any]:
    avg = ledger.averages(today)
    cats = ledger.category_averages(today)
    bal = ledger.balances(today)
    foreign = sum(abs(t.amount) for t in ledger.tx if t.currency != ledger.base and (today - t.date).days <= 365)
    return {"income": avg["income"], "expense": avg["expense"], "cats": cats, "liquid": bal["liquid"], "investment": bal["investment"], "loan": abs(bal["loan"]),
            "foreign_12m": round(foreign, 2), "months": avg["months"], "goals": [g for g in goals if g["status"] == "active"],
            "housing": profile.get("housing", ""), "country": profile.get("country", "FR"), "city": profile.get("city", ""),
            "employment": profile.get("employment", ""), "contract": profile.get("contract", ""), "currencies": profile.get("currencies", [])}


def _amount(topic: str, x: dict[str, Any], lang: str) -> tuple[float, str]:
    """(share of the budget exposed 0..1, sentence with the person's own numbers)."""
    c, inc = x["cats"], x["income"] or 1

    def m(*keys: str) -> float:
        return sum(c.get(k, 0) for k in keys)

    if not x["months"] and not x["liquid"]:
        return 0, ""
    if topic == "inflation" and x["expense"]:
        return 0.55, L(lang, f"You spend {eur(x['expense'], lang)} per month. Each extra point of inflation costs about {eur(x['expense'] * 0.12, lang)} per year.",
                       f"Vous dépensez {eur(x['expense'], lang)} par mois. Chaque point d'inflation coûte environ {eur(x['expense'] * 0.12, lang)} par an.")
    if topic == "rates":
        s = L(lang, f"You hold {eur(x['liquid'], lang)} in cash and savings; 0.25 points of interest on that is {eur(x['liquid'] * 0.0025, lang)} per year.",
              f"Vous détenez {eur(x['liquid'], lang)} de liquidités ; 0,25 point d'intérêt représente {eur(x['liquid'] * 0.0025, lang)} par an.")
        return min(0.15 + x["liquid"] / (inc * 60) + (0.35 if x["loan"] or m("loan") else 0), 0.8), s
    if topic == "employment":
        weak = x["contract"] in ("cdd", "interim", "freelance", "apprentice") or x["employment"] in ("self_employed", "unemployed")
        return 0.75 if weak else 0.5, L(lang, f"Your income averages {eur(x['income'], lang)} per month.", f"Votre revenu moyen est de {eur(x['income'], lang)} par mois.")
    if topic == "housing":
        r = m("rent")
        return min(r / inc * 1.8, 0.9) if r else 0.15, L(lang, f"You pay {eur(r, lang)} per month for housing. A 1% increase is {eur(r * 0.12, lang)} per year.",
                                                           f"Vous payez {eur(r, lang)} par mois pour votre logement. Une hausse de 1 % représente {eur(r * 0.12, lang)} par an.") if r else ""
    if topic == "energy":
        e = m("utilities")
        return min(0.2 + e / inc * 4, 0.8) if e else 0.15, L(lang, f"You pay {eur(e, lang)} per month for energy and water. A 10% rise would add {eur(e * 1.2, lang)} per year.",
                                                               f"Vous payez {eur(e, lang)} par mois d'énergie et d'eau. Une hausse de 10 % ajouterait {eur(e * 1.2, lang)} par an.") if e else ""
    if topic == "oil":
        e = m("transport", "travel")
        return min(0.1 + e / inc * 2, 0.6), L(lang, f"You spend {eur(e, lang)} per month on transport and travel, only part of which follows oil.",
                                               f"Vous dépensez {eur(e, lang)} par mois en transports et voyages, dont une partie seulement suit le pétrole.") if e else ""
    if topic == "currency":
        f = x["foreign_12m"]
        return (0.7 if f > 200 or x["currencies"] else 0.12), L(lang, f"You made {eur(f, lang)} of payments in other currencies over 12 months.",
                                                                  f"Vous avez réalisé {eur(f, lang)} d'opérations en devises sur 12 mois.") if f else ""
    if topic == "food":
        g = m("groceries")
        return min(0.15 + g / inc * 2, 0.7) if g else 0.2, L(lang, f"You spend {eur(g, lang)} per month on groceries. A 5% rise would add {eur(g * 0.6, lang)} per year.",
                                                               f"Vous dépensez {eur(g, lang)} par mois en courses. Une hausse de 5 % ajouterait {eur(g * 0.6, lang)} par an.") if g else ""
    if topic == "markets":
        i = x["investment"]
        return min(0.1 + i / (inc * 24), 0.8), L(lang, f"You hold {eur(i, lang)} in investment accounts.", f"Vous détenez {eur(i, lang)} sur des comptes d'investissement.") if i else ""
    if topic == "taxes":
        return 0.45, ""
    if topic == "trade":
        s = m("shopping")
        return min(0.15 + s / inc, 0.4), ""
    return 0.25, ""


GOAL_TOPICS = {"moving": ["housing"], "property": ["housing", "rates"], "car": ["oil", "rates", "trade"], "travel": ["currency", "oil"],
               "education": ["ai_work"], "career": ["employment", "ai_work"], "independence": ["markets", "rates", "inflation"], "emergency": ["employment"]}


SCOPE = {"france": ("France", "France"), "europe": ("Europe", "Europe"), "global": ("Global or not specified", "Mondiale ou non précisée"),
         "country": ("Another country", "Un autre pays")}
EVIDENCE = {"primary": ("primary source", "source primaire"), "corroborated": ("several independent sources", "plusieurs sources indépendantes"),
            "peer_reviewed": ("peer-reviewed", "évalué par des pairs"), "single_source": ("a single source", "une seule source"), "preprint": ("preprint", "prépublication")}


def relevance(ev: dict[str, Any], x: dict[str, Any], lang: str) -> dict[str, Any]:
    """0-100 with every factor listed: exposure (50), geography (25), goals (15), source strength (10)."""
    topics = [t for t in ev["topics"] if t in T]
    if not topics:
        return {"score": 0, "level": "none", "factors": [], "topic": None}
    from .taxonomy import in_headline
    head = {t for t in topics if in_headline(t, ev["title"])}
    exp = {t: _amount(t, x, lang) for t in topics}
    weight = {t: exp[t][0] * (1 if t in head else 0.45) for t in topics}  # a passing mention counts for less than the subject
    top = max(topics, key=lambda t: weight[t])
    share = weight[top]
    home = x["country"]
    euro = home in {"FR", "DE", "ES", "IT", "PT", "BE", "NL", "LU", "IE", "AT", "FI", "GR", "HR", "SK", "SI", "EE", "LV", "LT", "CY", "MT", "BG"}
    geo = {"france": 25 if home == "FR" else 3, "europe": 18 if euro else 5, "global": 9, "country": 3}[ev["scope"]]
    if ev["scope"] in ("country", "global") and top in ("housing", "employment", "taxes", "food"):
        geo = min(geo, 3)
        share *= 0.35  # another country's rents or jobs barely touch this person
    elif ev["scope"] == "country":
        share *= 0.55
    if x["housing"] == "tenant" and top == "housing":
        share = min(share + 0.15, 1)
    goals = [g["name"] for g in x["goals"] if any(t in GOAL_TOPICS.get(g["kind"], []) for t in topics)]
    src = {"primary": 10, "corroborated": 9, "peer_reviewed": 8, "single_source": 5, "preprint": 2}.get(ev["evidence_quality"], 4)
    if ev["status"] in ("speculation", "allegation", "analysis"):
        src = min(src, 2)
    score = round(share * 50 + geo + (15 if goals else 0) + src)
    from .taxonomy import TOPICS
    i = 1 if lang == "fr" else 0
    name = TOPICS[top][i]
    factors = [
        {"label": L(lang, f"Your exposure to {name.lower()}", f"Votre exposition : {name.lower()}"), "points": round(share * 50), "max": 50, "detail": exp[top][1]},
        {"label": L(lang, "Where it happens", "Lieu de l'événement"), "points": geo, "max": 25, "detail": SCOPE[ev["scope"]][i]},
        {"label": L(lang, "Your goals", "Vos objectifs"), "points": 15 if goals else 0, "max": 15, "detail": ", ".join(goals)},
        {"label": L(lang, "Strength of the source", "Solidité de la source"), "points": src, "max": 10, "detail": EVIDENCE[ev["evidence_quality"]][i] if ev["evidence_quality"] in EVIDENCE else ""},
    ]
    return {"score": score, "level": "high" if score >= 60 else "moderate" if score >= 38 else "low", "factors": factors, "topic": top}


def analysis(ev: dict[str, Any], x: dict[str, Any], lang: str) -> dict[str, Any] | None:
    rel = relevance(ev, x, lang)
    t = rel["topic"]
    if not t:
        return None
    i = 1 if lang == "fr" else 0
    d = T[t]
    scope = SCOPE[ev["scope"]][i]
    conf = {"primary": "high", "corroborated": "medium", "peer_reviewed": "medium"}.get(ev["evidence_quality"], "low")
    if ev["status"] in ("speculation", "allegation", "analysis"):
        conf = "low"
    return {"relevance": rel, "what": ev["summary"] or ev["title"], "scope": scope, "why": d["why"][i], "indicators": d["indicators"], "income": d["income"][i],
            "expenses": d["expenses"][i], "power": d["power"][i], "employment": d["employment"][i], "savings": d["savings"][i], "monitor": d["monitor"][i],
            "your_numbers": _amount(t, x, lang)[1], "confidence": conf, "method": "rules"}


# ------------------------------------------------------------ hypothetical scenarios
def scenario(ledger: Ledger, today: date, kind: str, value: float, extra: dict[str, float], lang: str) -> dict[str, Any]:
    """What-if on the person's average month. Not a forecast."""
    x = ledger.averages(today)
    liquid = ledger.balances(today)["liquid"]
    cats = ledger.category_averages(today)
    inc, exp = x["income"], x["expense"]
    ni, ne, notes, calc = inc, exp, [], ""
    if kind == "inflation":
        fixed_nominal = cats.get("loan", 0) + cats.get("rent", 0)
        ne = fixed_nominal + (exp - fixed_nominal) * (1 + value)
        calc = f"({exp:.2f} − {fixed_nominal:.2f}) × {1 + value:.3f} + {fixed_nominal:.2f}"
        notes = [L(lang, "Rent and loan repayments are held constant; everything else rises by the full rate. Income is unchanged.",
                   "Loyer et crédits restent constants ; tout le reste augmente du taux choisi. Le revenu ne change pas.")]
    elif kind == "rent":
        r = cats.get("rent", 0)
        ne = exp + r * value
        calc = f"{r:.2f} × {value:+.3f}"
        if not r:
            notes = [L(lang, "No rent was found in your transactions.", "Aucun loyer trouvé dans vos opérations.")]
    elif kind == "currency":
        share = extra.get("import_share", 0.15)
        passthrough = extra.get("pass_through", 0.4)
        foreign = sum(-t.amount for t in ledger.tx if t.currency != ledger.base and t.amount < 0 and (today - t.date).days <= 365) / 12
        up = 1 / (1 + value) - 1 if value > -0.95 else 0  # value is the change of the euro: -0.08 makes a dollar cost 8.7% more
        goods = sum(cats.get(k, 0) for k in ("shopping", "groceries", "transport", "utilities"))
        ne = exp + foreign * up + goods * share * passthrough * up
        calc = f"{foreign:.2f} × {up:.4f} + {goods:.2f} × {share} × {passthrough} × {up:.4f}"
        notes = [L(lang, f"Assumes {share:.0%} of your goods spending is priced in dollars and {passthrough:.0%} of the change reaches shelves. Both can be edited.",
                   f"Hypothèse : {share:.0%} de vos achats de biens dépendent du dollar et {passthrough:.0%} de la variation arrive en rayon. Modifiable.")]
    elif kind == "job_loss":
        ni = extra.get("benefit", 0)
        ne = x["essential"] + x["discretionary"] * (1 - extra.get("cut", 0.5))
        calc = f"{ni:.2f} − ({x['essential']:.2f} + {x['discretionary']:.2f} × {1 - extra.get('cut', 0.5):.2f})"
        notes = [L(lang, "Unemployment benefit is the amount you enter; France Travail calculates the real one from your pay history.",
                   "L'allocation est le montant que vous saisissez ; France Travail calcule le montant réel selon vos salaires passés.")]
    elif kind == "pay_and_prices":
        ni, ne = inc * (1 + value), exp * (1 + extra.get("expenses", 0))
        calc = f"{inc:.2f} × {1 + value:.3f} − {exp:.2f} × {1 + extra.get('expenses', 0):.3f}"
    net0, net1 = inc - exp, ni - ne
    months = None
    if net1 < 0:
        months = round(max(liquid, 0) / -net1, 1)
    real = None
    if kind == "inflation":
        real = round(inc / (1 + value), 2)
    return {"kind": kind, "value": value, "basis_months": x["months"], "before": {"income": inc, "expense": exp, "net": round(net0, 2)},
            "after": {"income": round(ni, 2), "expense": round(ne, 2), "net": round(net1, 2)}, "monthly_change": round(net1 - net0, 2),
            "annual_change": round((net1 - net0) * 12, 2), "months_of_reserve": months, "real_income": real, "liquid": round(liquid, 2),
            "calc": calc, "notes": notes}
