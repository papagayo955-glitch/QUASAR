"""Category defaults and merchant rules. The person's own corrections always win."""

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Category, CategoryRule
from .common import strip_accents

# key, English, French, kind, nature, essential
DEFAULTS = [
    ("salary", "Salary", "Salaire", "income", "fixed", True),
    ("bonus", "Bonus", "Prime", "income", "variable", False),
    ("freelance", "Freelance income", "Revenus indépendants", "income", "variable", False),
    ("benefits", "Benefits and allowances", "Aides et allocations", "income", "fixed", False),
    ("refunds", "Refunds", "Remboursements", "income", "variable", False),
    ("investment_income", "Investment income", "Revenus du capital", "income", "variable", False),
    ("other_income", "Other income", "Autres revenus", "income", "variable", False),
    ("rent", "Rent or mortgage", "Loyer ou crédit immobilier", "expense", "fixed", True),
    ("utilities", "Energy and water", "Énergie et eau", "expense", "fixed", True),
    ("telecom", "Phone and internet", "Téléphone et internet", "expense", "fixed", True),
    ("insurance", "Insurance", "Assurances", "expense", "fixed", True),
    ("loan", "Loan repayments", "Remboursements de crédit", "expense", "fixed", True),
    ("taxes", "Taxes", "Impôts et taxes", "expense", "fixed", True),
    ("groceries", "Groceries", "Courses alimentaires", "expense", "variable", True),
    ("transport", "Transport", "Transports", "expense", "variable", True),
    ("health", "Health", "Santé", "expense", "variable", True),
    ("childcare", "Childcare", "Garde d'enfants", "expense", "fixed", True),
    ("education", "Education", "Éducation", "expense", "variable", True),
    ("restaurants", "Restaurants and cafés", "Restaurants et cafés", "expense", "variable", False),
    ("entertainment", "Entertainment", "Loisirs", "expense", "variable", False),
    ("subscriptions", "Digital subscriptions", "Abonnements numériques", "expense", "fixed", False),
    ("sport", "Sport and gym", "Sport", "expense", "fixed", False),
    ("shopping", "Shopping", "Achats", "expense", "variable", False),
    ("travel", "Travel", "Voyages", "expense", "variable", False),
    ("personal_care", "Personal care", "Soins personnels", "expense", "variable", False),
    ("gifts", "Gifts and donations", "Cadeaux et dons", "expense", "variable", False),
    ("bank_fees", "Bank fees", "Frais bancaires", "expense", "variable", False),
    ("cash", "Cash withdrawals", "Retraits d'espèces", "expense", "variable", False),
    ("other_expense", "Other expenses", "Autres dépenses", "expense", "variable", False),
    ("transfer", "Transfer between own accounts", "Virement entre mes comptes", "transfer", "variable", False),
]

RULES: list[tuple[str, str, str]] = [
    # (sign, pattern on accent-free lowercase text, category key); first match wins
    ("+", r"salaire|payroll|\bpaie\b|salary|wages", "salary"),
    ("+", r"\bcaf\b|france travail|pole emploi|allocation|\bcpam\b.*ij", "benefits"),
    ("+", r"\bcpam\b|ameli|mutuelle|remb|refund|avoir", "refunds"),
    ("+", r"interet|dividend|coupon", "investment_income"),
    ("+", r"prime|bonus", "bonus"),
    ("*", r"livret|\bldds\b|\bpel\b|epargne|savings transfer|virement interne|\bto savings\b", "transfer"),
    ("-", r"retrait|\bdab\b|withdrawal|\batm\b", "cash"),
    ("-", r"loyer|foncia|nexity|citya|\brent\b|mortgage|credit immo", "rent"),
    ("-", r"\bedf\b|engie|totalenerg(?!.*station)|eni gas|veolia|\bsuez\b|eau de paris|ekwateur|octopus", "utilities"),
    ("-", r"free mobile|freebox|\bfree\b|orange|\bsfr\b|bouygues tel|\bsosh\b|red by|vodafone", "telecom"),
    ("-", r"\baxa\b|\bmaif\b|\bmacif\b|\bmatmut\b|\bgmf\b|allianz|groupama|assurance|insurance|\balan\b|luko|lemonade", "insurance"),
    ("-", r"cetelem|cofidis|sofinco|echeance|\bpret\b|loan", "loan"),
    ("-", r"\bdgfip\b|impot|tresor public|taxe", "taxes"),
    ("-", r"carrefour|monoprix|franprix|auchan|leclerc|\blidl\b|\baldi\b|intermarche|casino|picard|biocoop|naturalia|"
          r"super u|\bhyper u\b|\bu express\b|tesco|sainsbury|boulangerie|grand frais", "groceries"),
    ("-", r"\bratp\b|navigo|idf mobil|\btcl\b|\bvelib\b|uber(?! ?eats)|\bbolt\b|heetch|blablacar|total station|\besso\b|shell|"
          r"\bbp\b|station service|parking|autoroute|vinci|\blime\b|\bdott\b", "transport"),
    ("-", r"sncf|air france|easyjet|ryanair|transavia|airbnb|booking|hotel|expedia|eurostar|trainline|volotea", "travel"),
    ("-", r"pharmacie|docteur|\bdr\b|doctolib|hopital|clinique|dentiste|laboratoire|optic|pharmacy", "health"),
    ("-", r"netflix|spotify|disney|prime video|amazon prime|deezer|canal|youtube|icloud|apple com|google one|adobe|"
          r"openai|chatgpt|claude|notion|dropbox|microsoft|playstation|nintendo|audible|le monde|mediapart", "subscriptions"),
    ("-", r"basic fit|fitness|neoness|\bgym\b|salle de sport|decathlon|on air", "sport"),
    ("-", r"uber ?eats|deliveroo|just eat|restaurant|\bcafe\b|brasserie|bistro|mcdo|burger|kfc|sushi|pizza|starbucks|"
          r"\bbar\b|big mamma|paul\b", "restaurants"),
    ("-", r"cinema|ugc|pathe|\bmk2\b|theatre|concert|ticketmaster|fnac spectacle|musee|steam", "entertainment"),
    ("-", r"creche|nounou|assmat|pajemploi", "childcare"),
    ("-", r"universite|ecole|formation|udemy|coursera", "education"),
    ("-", r"coiff|sephora|barber|marionnaud|yves rocher", "personal_care"),
    ("-", r"cotisation carte|frais bancaire|commission|agios|bank fee", "bank_fees"),
    ("-", r"\bdon\b|croix rouge|unicef|medecins sans|donation", "gifts"),
    ("-", r"amazon|fnac|darty|zara|h&m|ikea|vinted|uniqlo|boulanger|leroy merlin|castorama|zalando|cdiscount|\bshein\b", "shopping"),
]
_compiled = [(s, re.compile(p), k) for s, p, k in RULES]


def create_defaults(db: Session, user_id: int) -> None:
    db.add_all(Category(user_id=user_id, key=k, name_en=en, name_fr=fr, kind=kind, nature=n, essential=e)
               for k, en, fr, kind, n, e in DEFAULTS)


class Suggester:
    def __init__(self, db: Session, user_id: int):
        cats = db.scalars(select(Category).where(Category.user_id == user_id)).all()
        self.by_key = {c.key: c for c in cats}
        self.by_id = {c.id: c for c in cats}
        self.learned = {r.merchant_key: r.category_id
                        for r in db.scalars(select(CategoryRule).where(CategoryRule.user_id == user_id))}

    def suggest(self, text: str, key: str, amount: float) -> tuple[int | None, str]:
        """Return (category id, reason). reason: learned | rule | none."""
        if key and key in self.learned:
            c = self.by_id.get(self.learned[key])
            if c and (c.kind == "transfer" or (c.kind == "income") == (amount > 0) or c.kind == "expense"):
                return c.id, "learned"
        s = strip_accents(text).lower().replace(".", " ").replace("-", " ").replace("*", " ")
        for sign, rx, k in _compiled:
            if sign != "*" and (sign == "+") != (amount > 0):
                continue
            if rx.search(s) and k in self.by_key:
                return self.by_key[k].id, "rule"
        fallback = self.by_key.get("other_income" if amount > 0 else "other_expense")
        return (fallback.id if fallback else None), "none"


def learn(db: Session, user_id: int, key: str, category_id: int) -> None:
    if not key:
        return
    r = db.scalar(select(CategoryRule).where(CategoryRule.user_id == user_id, CategoryRule.merchant_key == key))
    if r:
        r.category_id = category_id
    else:
        db.add(CategoryRule(user_id=user_id, merchant_key=key, category_id=category_id))
