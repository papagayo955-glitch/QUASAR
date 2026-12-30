"""Domains, financial topics and the keyword rules that assign them. English and French headlines."""

import re

from .common import strip_accents

DOMAINS: dict[str, tuple[str, str, str]] = {
    "geopolitics": ("Geopolitics", "Géopolitique", r"diplomat|sanction|foreign minister|foreign policy|summit|\bnato\b|\botan\b|kremlin|beijing|treaty|embassy|geopoliti|bilateral|president \w+ (?:meets|visits)|sommet|affaires etrangeres|\bun security council\b|election"),
    "conflict": ("Wars and conflicts", "Guerres et conflits", r"\bwar\b|ceasefire|airstrike|missile|troops|invasion|frontline|\bshelling|strikes? (?:on|against|kill)|(?:russian|us|israeli) (?:air)?strikes?|peacekeep|hostage|\bguerre\b|cessez.le.feu|frappe|offensive militaire|drone attack|gaza|insurgent|displaced"),
    "economics": ("Economics", "Économie", r"econom|inflation|\bgdp\b|\bpib\b|recession|growth|croissance|unemploy|chomage|wage|salaire|consumer price|prix a la consommation|tariff|trade|exports?|budget|deficit|\bdebt\b|\bdette\b|pouvoir d.achat|cost of living|menages|household spending|commerce|\bprices?\b|jobs"),
    "markets": ("Markets and monetary policy", "Marchés et politique monétaire", r"central bank|\becb\b|\bbce\b|federal reserve|\bfed\b|interest rates?|taux directeur|monetary|monetaire|\bbonds?\b|\byields?\b|stock market|shares|bourse|cac 40|euribor|\bbanks?\b|investors|\bfomc\b|credit"),
    "science": ("Science", "Science", r"scientist|researchers|physic|quantum|chemist|biolog|discover|experiment|species|fossil|genom|\bcern\b|scientifique|chercheurs"),
    "technology": ("AI and technology", "IA et technologie", r"artificial intelligence|\bai\b|intelligence artificielle|\bia\b|machine learning|language model|\bllms?\b|chip|semiconductor|software|robot|smartphone|tech (?:giant|firm|compan)|algorithm|neural|\bapp\b|openai|anthropic|nvidia|google|apple|meta\b|microsoft"),
    "medicine": ("Biotechnology and medicine", "Biotechnologie et médecine", r"vaccin|cancer|drug trial|clinical trial|\bnhs\b|disease|maladie|virus|patient|medicin|therap|hospital|hopital|gene edit|crispr|epidemi|health|ebola|outbreak|cholera|measles|rougeole|\bflu\b"),
    "organized_crime": ("Organised crime", "Crime organisé", r"mafia|cartel|organi[sz]ed crime|traffick|smuggl|money launder|blanchiment|trafic de|narco|crime (?:group|ring|network)|gang"),
    "corruption": ("Corruption and power", "Corruption et pouvoir", r"corrupt|bribe|embezzl|oligarch|kickback|pot.de.vin|detournement de fonds|offshore|shell compan|abuse of power|conflict of interest"),
    "radicalization": ("Radicalisation and extremism", "Radicalisation et extrémisme", r"extremis|terroris|radicali|jihad|far.right|far.left|neo.nazi|hate group|attentat"),
    "society": ("Sociology and demographics", "Sociologie et démographie", r"population|demograph|birth rate|fertility|natalite|migra|inequal|inegal|ageing|vieillissement|census|recensement|poverty|pauvrete|habitants|gender|protest|(?<!russian )(?<!israeli )strikes?\b(?! on| against| kill)|greve"),
    "philosophy": ("Philosophy and ideas", "Philosophie et idées", r"philosoph|ethic|moral|consciousness|conscience|epistemolog|metaphysic|meaning of|existential|stoic|\bkant\b|nietzsche|free will"),
    "history": ("History and archaeology", "Histoire et archéologie", r"archaeolog|archeolog|ancient|medieval|roman empire|neolithic|holocene|excavat|historian|bronze age|century.old|tomb"),
    "climate": ("Environment and climate", "Environnement et climat", r"climat|global warming|emission|carbon|biodivers|deforest|flood|inondation|drought|secheresse|wildfire|heatwave|canicule|pollution|\bel nino\b|hurricane|\bstorms?\b|tempete|typhoon|cyclone"),
    "energy": ("Energy and resources", "Énergie et ressources", r"\boil\b(?! spill| paint)|petrole|\bgas\b|\bgaz\b|electricit|nuclear|nucleaire|\bopec\b|\bopep\b|renewable|solar|wind farm|energy|energie|batter|lithium|hydrogen|carburant|fuel|rare earth"),
    "cybersecurity": ("Cybersecurity", "Cybersécurité", r"cyber|hack|ransomware|malware|phishing|data breach|botnet|vulnerabilit|zero.day|fuite de donnees|ddos|spyware"),
    "law": ("International law and legislation", "Droit et législation", r"\bcourt\b|tribunal|legislat|\blaws?\b|\bloi\b|human rights|droits humains|\bicc\b|\bicj\b|ruling|lawsuit|prosecut|regulation|parliament|decret|justice"),
    "culture": ("Culture and arts", "Culture et arts", r"film|cinema|novel|book|roman|museum|musee|music|album|artist|theatre|literat|festival|exhibition|exposition|actor|painting|\btv\b"),
    "space": ("Space and astronomy", "Espace et astronomie", r"\bnasa\b|spacecraft|astronaut|telescope|galax|planet|\bmoon\b|\blune\b|\bmars\b|orbit|asteroid|rocket|satellite|black hole|supernova|sortie spatiale|\biss\b|spationaute|\besa\b|stellar"),
    "education": ("Education and research", "Éducation et recherche", r"school|universit|student|teacher|ecole|enseign|education|exam|curriculum|etudiant|bachelier|tuition"),
}

# Financial topics drive the personal impact analysis.
TOPICS: dict[str, tuple[str, str, str]] = {
    "inflation": ("Inflation", "Inflation", r"inflation|consumer prices?|prix a la consommation|cost of living|cout de la vie|\bcpi\b|\bipc\b|pouvoir d.achat|purchasing power|price rises?|hausse des prix"),
    "rates": ("Interest rates", "Taux d'intérêt", r"interest rates?|taux d.interet|taux directeur|monetary policy|politique monetaire|euribor|deposit facility|key rates|livret a|mortgage rates?|taux immobilier|rate (?:cut|hike|rise|decision)|governing council|fomc"),
    "employment": ("Employment and wages", "Emploi et salaires", r"unemploy|chomage|\bjobs?\b|\bemploi|layoff|licenciement|hiring|recrutement|labou?r market|marche du travail|wages?\b|salaires?\b|\bsmic\b|job cuts|redundanc|workforce|chomeurs"),
    "housing": ("Housing", "Logement", r"housing|logement|\brents?\b|\bloyers?\b|mortgage|immobilier|house prices?|home prices|tenant|locataire|landlord|encadrement des loyers"),
    "energy": ("Energy prices", "Prix de l'énergie", r"energy (?:prices?|bills?|costs?)|electricit|prix de l.energie|\bgas prices?|prix du gaz|power prices|tarifs? reglement|heating|chauffage"),
    "oil": ("Oil and fuel", "Pétrole et carburants", r"\boil\b(?! spill| paint)|petrole|crude|brent|\bopec|\bopep|petrol\b|gasoline|carburant|diesel|gazole|fuel prices?|strait of hormuz"),
    "currency": ("Currencies", "Devises", r"exchange rate|taux de change|\beuro (?:falls|rises|slides|hits|weak|strong)|(?:the|stronger|weaker|us|du|le) dollar\b|currency|currencies|devises\b|forex|digital euro|euro numerique"),
    "trade": ("International trade", "Commerce international", r"tariffs?|droits de douane|trade (?:war|deal|talks|agreement|deficit)|export|import (?:dut|ban)|supply chain|chaine d.approvisionnement|commerce exterieur|mercosur|\bwto\b|\bomc\b"),
    "taxes": ("Taxes and public finances", "Impôts et finances publiques", r"\btax(?:es|ation)?\b|impots?\b|fiscal|budget 20\d\d|loi de finances|\bcsg\b|\btva\b|\bvat\b|pension reform|reforme des retraites|cotisations|public debt|dette publique|deficit public|austerity|allocations"),
    "markets": ("Financial markets", "Marchés financiers", r"stock market|shares (?:fall|rise|jump|drop|slump)|wall street|\bbourse\b|cac 40|bond (?:yield|market)|\bcrypto|bitcoin|investors|marches financiers|\bnasdaq|s&p 500|gold price"),
    "food": ("Food prices", "Prix alimentaires", r"food prices?|prix alimentaires|grocer|supermarket|supermarche|wheat|\bble\b|harvest|recolte|agricult|egalim|grande distribution"),
    "ai_work": ("AI and work", "IA et travail", r"(?:\bai\b|artificial intelligence|intelligence artificielle|\bia\b).*(?:jobs?|work|emploi|travail|labou?r|employ|office)|automation|automatisation"),
}
_D = {k: re.compile(v[2]) for k, v in DOMAINS.items()}
_T = {k: re.compile(v[2]) for k, v in TOPICS.items()}
_FRANCE = re.compile(r"\bfrance\b|\bfrench\b|francais|\binsee\b|\bparis\b|macron|bercy|matignon|elysee|assemblee nationale|occitanie|\blyon\b|marseille")
_EUROPE = re.compile(r"europe|euro area|eurozone|zone euro|\becb\b|\bbce\b|\beu\b|\bue\b|brussels|bruxelles|german|allemagne|ital|spain|espagn|poland|ukrain")
_COUNTRY = re.compile(r"\buk\b|britain|\bu\.?s\.?\b|america|china|chinese|russia|india|japan|iran|israel|gaza|brazil|nigeria|korea|sudan|yemen|syria|turkey|england|scotland|wales")
ALLEG = re.compile(r"alleg|accus|suspect|presume|soupconn|reportedly|claims? that|denies|charged with|mis en examen")
SPEC = re.compile(r"\bcould\b|\bmay\b|\bmight\b|pourrait|risque de|what if|\?$|set to\b|expected to|menace de")
ANALYSIS = re.compile(r"^(?:why|how|what|pourquoi|comment)\b|analysis|analyse|explained|opinion|decryptage|the big question")


# Words that mark consequences for many people, and words that mark routine or promotional items. They adjust significance, and the interface says so.
STAKES = re.compile(r"\bwar\b|ceasefire|cessez.le.feu|\bkill|\bdead\b|\bmorts?\b|(?<!shark )(?<!heart )attack|attaque|missile|strikes? on|invasion|sanction|treaty|traite\b|election|coup\b|resign|demission|supreme court|constitution|emergency|urgence|earthquake|seisme|outbreak|epidemi|pandemi|famine|inflation|interest rate|taux directeur|recession|crisis|\bcrise|breakthrough|first (?:ever|time|evidence)|parliament|\bban(?:s|ned)?\b|summit|sommet|nuclear|nucleaire|climate|data breach|ransomware|indict|corrupt")
ROUTINE = re.compile(r"correction:|corrigendum|erratum|retraction:|\bawards?\b|\bapod\b|podcast|\bquiz\b|in pictures|en images|photos? of|picture of|countdown|explained$|\bvideo\b|obituar|celebrity|\bstar\b|recipe|horoscope|how to |honou?rs? list|best of|look back|top \d+|\btb \d|technical bulletin|round.?up|newsletter|call for (?:papers|proposals)|job opening|webinar|calendar")


def norm(text: str) -> str:
    return strip_accents(text).lower()


def classify(title: str, summary: str, prior: list[str]) -> tuple[str, list[str], str]:
    """Return (domain, topics, scope). The headline counts triple; the source's own field breaks near ties."""
    t, s = norm(title), norm(summary)[:800]
    score = {k: 3 * len(rx.findall(t)) + min(len(rx.findall(s)), 4) for k, rx in _D.items()}
    for i, p in enumerate(prior):
        score[p] = score.get(p, 0) + (2.5 if i == 0 else 1.5)
    domain = max(score, key=lambda k: score[k]) if any(score.values()) else "society"
    topics = [k for k, rx in _T.items() if rx.search(t) or len(rx.findall(s)) >= 2]
    both = f"{t} {s[:300]}"
    scope = "france" if _FRANCE.search(both) else "europe" if _EUROPE.search(both) else "country" if _COUNTRY.search(both) else "global"
    return domain, topics, scope


def nature(title: str, source_type: str) -> str:
    """What kind of statement a headline is: confirmed event, allegation, speculation, analysis or research."""
    t = norm(title)
    if source_type in ("research", "preprint"):
        return "research"
    if source_type == "essay" or ANALYSIS.search(t):
        return "analysis"
    if ALLEG.search(t):
        return "allegation"
    if SPEC.search(t):
        return "speculation"
    return "official" if source_type == "official" else "reported"


def in_headline(topic: str, title: str) -> bool:
    return topic in _T and bool(_T[topic].search(norm(title)))
