"""Report content is built once as neutral blocks, then rendered to PDF, Excel or CSV."""

import csv
import io
import re
import zipfile
from datetime import date, timedelta
from typing import Any
from xml.sax.saxutils import escape

from sqlalchemy import select

from ..deps import Ctx
from ..models import Goal, Scenario, Subscription
from . import forecast as fc
from . import impact, insights, news, purchasing, recurring
from .common import L, add_months, eur, pct, period_bounds
from .goals import view as goal_view
from .ledger import Ledger
from .lifestyle import Simulation, simulate
from .overview import overview, series
from .salary_fr import SalaryInput, gross_for_net

TYPES = ("monthly", "quarterly", "annual", "income_expense", "savings", "subscriptions", "forecast", "salary", "lifestyle", "economic")
Block = dict[str, Any]


def text(s: str) -> Block:
    return {"type": "text", "text": s}


def table(title: str, columns: list[str], rows: list[list[Any]], money: list[int] | None = None) -> Block:
    return {"type": "table", "title": title, "columns": columns, "rows": rows, "money": money or []}


def chart(title: str, kind: str, labels: list[str], sets: list[tuple[str, list[float]]]) -> Block:
    return {"type": "chart", "title": title, "kind": kind, "labels": labels, "series": [{"name": n, "values": v} for n, v in sets]}


def build(ctx: Ctx, kind: str, anchor: date, options: dict[str, Any]) -> dict[str, Any]:
    lang, today = ctx.lang, ctx.today
    led = Ledger(ctx.db, ctx.user)
    rec = recurring.detect(led, today)
    goals = [goal_view(g, today) for g in ctx.db.scalars(select(Goal).where(Goal.user_id == ctx.user.id).order_by(Goal.priority))]

    def t(en: str, fr: str) -> str:
        return L(lang, en, fr)

    def cat(k: str) -> str:
        c = led.cats.get(k)
        return (c.name_fr if lang == "fr" else c.name_en) if c else t("Uncategorised", "Sans catégorie")

    names = {"monthly": t("Monthly financial report", "Rapport financier mensuel"), "quarterly": t("Quarterly financial report", "Rapport financier trimestriel"),
             "annual": t("Annual financial review", "Bilan financier annuel"), "income_expense": t("Income and expense statement", "État des revenus et dépenses"),
             "savings": t("Savings report", "Rapport d'épargne"), "subscriptions": t("Subscription report", "Rapport des abonnements"),
             "forecast": t("Financial forecast", "Prévision financière"), "salary": t("Salary comparison", "Comparaison de salaires"),
             "lifestyle": t("Lifestyle simulation", "Simulation de train de vie"), "economic": t("Economic impact report", "Rapport d'impact économique")}
    blocks: list[Block] = []
    basis = [t("Amounts come from your recorded transactions unless marked otherwise.", "Les montants proviennent de vos opérations enregistrées, sauf mention contraire.")]
    period = ""

    if kind in ("monthly", "quarterly", "annual", "income_expense"):
        gran = {"monthly": "month", "quarterly": "quarter", "annual": "year", "income_expense": options.get("granularity", "month")}[kind]
        gran = gran if gran in ("month", "quarter", "year") else "month"
        o = overview(led, rec, gran, anchor, today)
        fg, pv, period = o["figures"], o["previous"], o["label"]
        start, end = period_bounds(gran, anchor)
        inc, exp, net = fg["income"]["value"], fg["expense"]["value"], fg["net"]["value"]
        s = t(f"You received {eur(inc, lang)} and spent {eur(exp, lang)}, which leaves {eur(net, lang)}.", f"Vous avez reçu {eur(inc, lang)} et dépensé {eur(exp, lang)} : il reste {eur(net, lang)}.")
        if o["has_previous"] and pv["expense"]:
            ch = exp / pv["expense"] - 1
            s += " " + t(f"Spending is {pct(abs(ch))} {'higher' if ch > 0 else 'lower'} than in the previous {gran}{' over the same number of days' if o['partial'] else ''}.",
                         f"Les dépenses sont {'en hausse' if ch > 0 else 'en baisse'} de {pct(abs(ch))} par rapport à la période précédente{' sur le même nombre de jours' if o['partial'] else ''}.")
        blocks.append(text(s))
        blocks.append(table(t("Summary", "Synthèse"), [t("Item", "Poste"), t("This period", "Cette période"), t("Previous", "Précédente")], [
            [t("Income", "Revenus"), inc, pv["income"]], [t("Expenses", "Dépenses"), exp, pv["expense"]], [t("of which fixed", "dont fixes"), fg["fixed"]["value"], pv["fixed"]],
            [t("of which variable", "dont variables"), fg["variable"]["value"], pv["variable"]], [t("Net saved", "Épargne nette"), net, pv["net"]],
            [t("Net position at period end", "Position nette en fin de période"), fg["net_position"]["value"], None]], [1, 2]))
        sr = series(led, "month", min(end - timedelta(days=1), today), 12, today)
        blocks.append(chart(t("Income and spending by month", "Revenus et dépenses par mois"), "bar", [x["label"] for x in sr],
                            [(t("Income", "Revenus"), [x["income"] for x in sr]), (t("Expenses", "Dépenses"), [x["expense"] for x in sr])]))
        blocks.append(table(t("Spending by category", "Dépenses par catégorie"), [t("Category", "Catégorie"), t("Amount", "Montant"), t("Share", "Part"), t("Previous", "Précédente")],
                            [[cat(d["key"]), d["amount"], pct(d["amount"] / exp) if exp else "", d["previous"]] for d in o["distribution"]], [1, 3]))
        if kind == "income_expense":
            inc_by: dict[str, float] = {}
            for x in led.between(start, end):
                if x.kind == "income":
                    inc_by[x.cat_key] = inc_by.get(x.cat_key, 0) + x.amount
            blocks.append(table(t("Income by category", "Revenus par catégorie"), [t("Category", "Catégorie"), t("Amount", "Montant")],
                                [[cat(k), round(v, 2)] for k, v in sorted(inc_by.items(), key=lambda y: -y[1])], [1]))
        else:
            big = sorted((x for x in led.between(start, end) if x.kind == "expense"), key=lambda x: x.amount)[:10]
            blocks.append(table(t("Largest expenses", "Plus grosses dépenses"), ["Date", t("Merchant", "Marchand"), t("Category", "Catégorie"), t("Amount", "Montant")],
                                [[x.date.isoformat(), x.merchant or x.description, cat(x.cat_key), -x.amount] for x in big], [3]))
            if start <= today < add_months(end, 1) and (seen := insights.build(led, rec, goals, today, lang)[:6]):
                blocks.append(text(t(f"Observations as of {today:%d/%m/%Y}, from all your recent transactions:", f"Observations au {today:%d/%m/%Y}, à partir de toutes vos opérations récentes :")))
                for i in seen:
                    blocks.append(text(f"{i['title']}. {i['body']} [{i['calc']}]"))
    elif kind == "savings":
        sr = series(led, "month", today, 12, today)
        period = f"{sr[0]['label']} – {sr[-1]['label']}" if sr else ""
        avg = led.averages(today)
        blocks.append(text(t(f"You keep {eur(avg['net'], lang)} per month on average over {avg['months']} full months.", f"Vous conservez {eur(avg['net'], lang)} par mois en moyenne sur {avg['months']} mois complets.")))
        blocks.append(chart(t("Cash and savings at month end", "Liquidités en fin de mois"), "line", [x["label"] for x in sr], [(t("Balance", "Solde"), [x["liquid"] for x in sr])]))
        blocks.append(table(t("Monthly savings", "Épargne mensuelle"), [t("Month", "Mois"), t("Income", "Revenus"), t("Expenses", "Dépenses"), t("Net", "Net"), t("Rate", "Taux")],
                            [[x["label"], x["income"], x["expense"], x["net"], pct(x["savings_rate"]) if x["savings_rate"] is not None else ""] for x in sr], [1, 2, 3]))
        blocks.append(table(t("Goals", "Objectifs"), [t("Goal", "Objectif"), t("Target", "Cible"), t("Saved", "Épargné"), t("Progress", "Avancement"), t("Projected", "Projection")],
                            [[g["name"], g["target_amount"], g["saved_amount"], pct(g["progress"]), g["projected_date"]["value"] or "–"] for g in goals], [1, 2]))
        basis.append(t("Projected dates assume your planned contribution continues unchanged.", "Les dates projetées supposent des versements constants."))
    elif kind == "subscriptions":
        subs = list(ctx.db.scalars(select(Subscription).where(Subscription.user_id == ctx.user.id, Subscription.status == "active")))
        det = [r for r in rec if r["active"] and r["direction"] == "out"]
        total = sum(r["annual"] for r in det)
        period = today.isoformat()
        blocks.append(text(t(f"{len(det)} active recurring payments cost {eur(total, lang)} per year.", f"{len(det)} paiements récurrents actifs coûtent {eur(total, lang)} par an.")))
        blocks.append(table(t("Detected in your transactions", "Détectés dans vos opérations"), [t("Name", "Nom"), t("Category", "Catégorie"), t("Cadence", "Rythme"), t("Amount", "Montant"), t("Per year", "Par an"), t("Next", "Prochain")],
                            [[r["name"], cat(r["category"]), r["cadence"], r["amount"], r["annual"], r["next"]] for r in det], [3, 4]))
        if subs:
            blocks.append(table(t("Tracked by you", "Suivis par vous"), [t("Name", "Nom"), t("Price", "Prix"), t("Cadence", "Rythme"), t("Renewal", "Échéance")],
                                [[s.name, float(s.price), s.cadence, s.renewal_date.isoformat() if s.renewal_date else ""] for s in subs], [1]))
        basis.append(t("Annual costs multiply the latest typical amount by the number of payments per year.", "Le coût annuel multiplie le dernier montant habituel par le nombre de paiements."))
    elif kind == "forecast":
        inf = purchasing.inflation_reference(ctx.db)
        months = max(3, min(int(options.get("months", 24)), 120))
        r = fc.run(led, today, months, inf["value"], {}, [])
        lab = {"conservative": t("Conservative", "Prudent"), "realistic": t("Realistic", "Réaliste"), "optimistic": t("Optimistic", "Optimiste")}
        paths = r["scenarios"]
        period = f"{months} {t('months', 'mois')}"
        blocks.append(text(t("These are mathematical projections from past months. They are not guaranteed.", "Projections mathématiques à partir des mois passés, sans garantie.")))
        blocks.append(chart(t("Projected cash and savings", "Liquidités projetées"), "line", [p["month"] for p in paths["realistic"]["path"]], [(lab[k], [p["balance"] for p in v["path"]]) for k, v in paths.items()]))
        blocks.append(table(t("Scenarios", "Scénarios"), [t("Scenario", "Scénario"), t("Income growth", "Hausse revenus"), t("Price growth", "Hausse prix"), t("Variable spending", "Dépenses variables"), t("Unexpected per month", "Imprévus par mois"), t("End balance", "Solde final")],
                            [[lab[k], pct(v["assumptions"]["income_growth"], 1), pct(v["assumptions"]["expense_growth"], 1), f"× {v['assumptions']['variable_factor']}", v["assumptions"]["unexpected_monthly"], v["end_balance"]] for k, v in paths.items()], [4, 5]))
        b = r["baseline"]
        basis.append(t(f"Baseline: medians over {b['months']} full months, income {b['income']}, fixed {b['fixed']}, variable {b['variable']}. Inflation {pct(inf['value'], 1)} ({inf['source']}, {inf['period']}).",
                       f"Base : médianes sur {b['months']} mois complets, revenus {b['income']}, fixes {b['fixed']}, variables {b['variable']}. Inflation {pct(inf['value'], 1)} ({inf['source']}, {inf['period']})."))
    elif kind == "salary":
        nets = [float(x) for x in options.get("nets", [])][:6] or [1700.0, 2000.0, 2500.0, 3000.0]
        inp = SalaryInput.model_validate(ctx.user.profile.get("salary") or {})
        avg = led.averages(today)
        rows = []
        for n in sorted(nets):
            g = gross_for_net(n, inp, True)
            rows.append([eur(n, lang), g["gross_monthly"], g["gross_annual"], g["net_before_tax_monthly"], pct(g["withholding_rate"], 1), round(n - avg["expense"], 2) if avg["months"] else None])
        blocks.append(table(t("Net salaries compared", "Salaires nets comparés"), [t("Net after tax", "Net après impôt"), t("Gross per month", "Brut mensuel"), t("Gross per year", "Brut annuel"), t("Net before tax", "Net avant impôt"), t("Withholding", "Prélèvement"), t("Left at current spending", "Reste à dépenses constantes")], rows, [1, 2, 3, 5]))
        basis.append(t("Estimates from French rates verified for 2026 and the 2027 ceiling. Your payslip prevails.", "Estimations selon les taux français vérifiés pour 2026 et le plafond 2027. Votre bulletin de paie fait foi."))
    elif kind == "lifestyle":
        saved = list(ctx.db.scalars(select(Scenario).where(Scenario.user_id == ctx.user.id, Scenario.kind == "lifestyle").order_by(Scenario.id)))
        if not saved:
            blocks.append(text(t("No saved simulation. Save one in the Lifestyle simulator first.", "Aucune simulation enregistrée. Enregistrez-en une dans le Simulateur.")))
        for s_ in saved[:8]:
            r = simulate(led, Simulation.model_validate(s_.data), goals, today, lang)
            f = r["figures"]
            blocks.append(table(f"{s_.name}: {r['verdict']}", [t("Item", "Poste"), t("Amount", "Montant")], [[t("Up-front cost", "Coût initial"), f["upfront"]["value"]], [t("Monthly impact", "Impact mensuel"), f["monthly_impact"]["value"]],
                                [t("Left each month", "Reste mensuel"), f["margin_after"]["value"]], [t("Income required", "Revenu nécessaire"), f["required_income"]["value"]]], [1]))
            blocks.extend(text(c["text"]) for c in r["checks"])
    elif kind == "economic":
        x = impact.exposures(led, ctx.user.profile, goals, today)
        from ..models import now
        evs = [(a["relevance"]["score"], e, a) for e in news.load_events(ctx.db, now() - timedelta(days=30), topics_only=True, limit=300) if (a := impact.analysis(e, x, lang))]
        evs.sort(key=lambda z: -z[0])
        fr = news.freshness(ctx.db)
        period = today.isoformat()
        blocks.append(text(t(f"{len(evs)} stored developments touch personal finances. Sources last updated: {fr['last_success'] or 'never'}.", f"{len(evs)} développements enregistrés touchent les finances personnelles. Dernière mise à jour : {fr['last_success'] or 'jamais'}.")))
        for sc, e, a in evs[:8]:
            src = e["articles"][0]
            blocks.append(text(f"{e['title']} ({a['relevance']['level']}, {sc}/100). {a['why']} {a['your_numbers']} {a['expenses']} {src['source']}, {src['published_at'][:10]}: {src['url']}"))
        from .indicators import dashboard
        blocks.append(table(t("Indicators", "Indicateurs"), [t("Indicator", "Indicateur"), t("Value", "Valeur"), t("Unit", "Unité"), t("Period", "Période"), "Source"],
                            [[i["name"], i["latest"]["value"], i["unit"], i["latest"]["period"] + (" (projection)" if i["latest"]["projection"] else ""), i["source"]] for i in dashboard(ctx.db, lang) if i["latest"]]))
        basis.append(t("Relevance measures your exposure to a topic, not the probability of a loss.", "La pertinence mesure votre exposition à un sujet, pas la probabilité d'une perte."))
    else:
        raise ValueError("Unknown report type.")
    return {"kind": kind, "title": names[kind], "period": period, "generated": today.isoformat(), "currency": led.base, "blocks": blocks, "basis": basis, "language": lang}


# ------------------------------------------------------------ renderers
def safe_cell(v: Any) -> Any:
    """Stop spreadsheet programs from running text such as =cmd() that arrived in a bank label."""
    return f"'{v}" if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def to_csv(r: dict[str, Any]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow([r["title"], r["period"], r["generated"]])
    for b in r["blocks"]:
        w.writerow([])
        if b["type"] == "text":
            w.writerow([safe_cell(b["text"])])
        elif b["type"] == "table":
            w.writerow([b["title"]])
            w.writerow(b["columns"])
            for row in b["rows"]:
                w.writerow([f"{c:.2f}".replace(".", ",") if isinstance(c, float) else safe_cell(c) for c in row])
    w.writerow([])
    for x in r["basis"]:
        w.writerow([x])
    return ("\ufeff" + buf.getvalue()).encode()


def to_xlsx(r: dict[str, Any]) -> bytes:
    from openpyxl import Workbook
    from openpyxl.chart import BarChart, LineChart, Reference
    from openpyxl.styles import Alignment, Font
    wb = Workbook()
    ws = wb.active
    ws.title = "Report"
    ws["A1"], ws["A2"] = r["title"], f"{r['period']}  {r['generated']}"
    ws["A1"].font = Font(size=16, bold=True)
    row = 4
    for b in r["blocks"]:
        if b["type"] == "text":
            ws.cell(row, 1, safe_cell(b["text"])).alignment = Alignment(wrap_text=True, vertical="top")
            ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=6)
            ws.row_dimensions[row].height = 15 * (len(b["text"]) // 95 + 1)
            row += 2
        elif b["type"] == "table":
            ws.cell(row, 1, b["title"]).font = Font(bold=True, size=12)
            for j, c in enumerate(b["columns"], 1):
                ws.cell(row + 1, j, c).font = Font(bold=True)
            for i, line in enumerate(b["rows"]):
                for j, v in enumerate(line, 1):
                    c = ws.cell(row + 2 + i, j, safe_cell(v))
                    if j - 1 in b["money"]:
                        c.number_format = '#,##0.00 "€"' if r["currency"] == "EUR" else "#,##0.00"
            row += len(b["rows"]) + 4
        else:
            cs = wb.create_sheet(f"Chart {len(wb.sheetnames)}")
            cs.append([b["title"], *[s["name"] for s in b["series"]]])
            for i, lab in enumerate(b["labels"]):
                cs.append([lab, *[s["values"][i] for s in b["series"]]])
            ch = BarChart() if b["kind"] == "bar" else LineChart()
            ch.title, ch.width, ch.height = b["title"], 24, 11
            n = len(b["labels"]) + 1
            ch.add_data(Reference(cs, min_col=2, max_col=1 + len(b["series"]), min_row=1, max_row=n), titles_from_data=True)
            ch.set_categories(Reference(cs, min_col=1, min_row=2, max_row=n))
            ch.x_axis.delete = ch.y_axis.delete = False
            cs.add_chart(ch, "F2")
    for x in r["basis"]:
        ws.cell(row, 1, x).font = Font(italic=True, color="666666")
        row += 1
    for col, width in zip("ABCDEF", (38, 20, 18, 18, 18, 22), strict=True):
        ws.column_dimensions[col].width = width
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def to_pdf(r: dict[str, Any]) -> bytes:
    from reportlab.graphics.charts.barcharts import VerticalBarChart
    from reportlab.graphics.charts.legends import Legend
    from reportlab.graphics.charts.linecharts import HorizontalLineChart
    from reportlab.graphics.shapes import Drawing
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    ink, soft, line = colors.HexColor("#16201b"), colors.HexColor("#5d6862"), colors.HexColor("#d5dad7")
    pal = [colors.HexColor(c) for c in ("#1f7a52", "#c4672a", "#3a72b0", "#6f61c0")]
    body = ParagraphStyle("b", fontName="Helvetica", fontSize=9.5, leading=14, textColor=ink, spaceAfter=6)
    cell = ParagraphStyle("c", parent=body, fontSize=8.5, leading=11, spaceAfter=0)
    num = ParagraphStyle("n", parent=cell, alignment=TA_RIGHT)
    h1 = ParagraphStyle("h1", parent=body, fontName="Helvetica-Bold", fontSize=20, leading=25, spaceAfter=2)
    h2 = ParagraphStyle("h2", parent=body, fontName="Helvetica-Bold", fontSize=11.5, leading=16, spaceBefore=8, spaceAfter=4, keepWithNext=1)
    small = ParagraphStyle("s", parent=body, fontSize=8, leading=11, textColor=soft)

    def clean(s: Any) -> str:
        s = re.sub(r"\b(\d{4})-(\d{2})-(\d{2})\b", r"\3/\2/\1", str(s))
        s = re.sub(r"^(\d{4})-(\d{2})$", r"\2/\1", s).replace("\u202f", "\u00a0").replace("\u2212", "-").replace("–", "-")
        return escape(s.encode("cp1252", "replace").decode("cp1252"))

    flow: list[Any] = [Paragraph(clean(r["title"]), h1), Paragraph(clean(f"{re.sub(r'^(\d{4})-(\d{2})$', r'\2/\1', r['period'])}{', ' if r['period'] else ''}{'généré le' if r['language'] == 'fr' else 'generated on'} {r['generated']}"), small), Spacer(1, 5 * mm)]
    width = A4[0] - 40 * mm
    for b in r["blocks"]:
        if b["type"] == "text":
            flow.append(Paragraph(clean(b["text"]), body))
        elif b["type"] == "table":
            head = [Paragraph(f"<b>{clean(c)}</b>", num if j in b["money"] else cell) for j, c in enumerate(b["columns"])]
            rows = [[Paragraph(clean(eur(v, r["language"], True) if j in b["money"] and isinstance(v, int | float) else ("" if v is None else v)), num if j in b["money"] or (isinstance(v, str) and v.endswith("%")) else cell)
                     for j, v in enumerate(x)] for x in b["rows"]]
            n = len(b["columns"])
            first = 0.34 if n <= 4 else 0.24
            tb = Table([head, *rows], colWidths=[width * first] + [width * (1 - first) / (n - 1)] * (n - 1) if n > 1 else [width], repeatRows=1)
            tb.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, 0), 0.8, ink), ("LINEBELOW", (0, 1), (-1, -1), 0.3, line), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                    ("LEFTPADDING", (0, 0), (-1, -1), 2), ("RIGHTPADDING", (0, 0), (-1, -1), 2), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
            flow += [Paragraph(clean(b["title"]), h2), tb, Spacer(1, 3 * mm)]
        elif b["labels"]:
            d = Drawing(width, 175)
            ch: Any = VerticalBarChart() if b["kind"] == "bar" else HorizontalLineChart()
            ch.x, ch.y, ch.width, ch.height = 48, 30, width - 58, 115
            ch.data = [tuple(s["values"]) for s in b["series"]]
            step = max(1, len(b["labels"]) // 8 + 1)
            ch.categoryAxis.categoryNames = [x if i % step == 0 else "" for i, x in enumerate(b["labels"])]
            ch.categoryAxis.labels.fontSize = ch.valueAxis.labels.fontSize = 7
            ch.categoryAxis.labels.dy = -4
            ch.categoryAxis.strokeColor = ch.valueAxis.gridStrokeColor = line
            ch.valueAxis.visibleGrid, ch.valueAxis.strokeWidth, ch.valueAxis.gridStrokeWidth = 1, 0, 0.4
            ch.valueAxis.labelTextFormat = lambda v: f"{v:,.0f}".replace(",", " ")
            for i in range(len(b["series"])):
                if b["kind"] == "bar":
                    ch.bars[i].fillColor, ch.bars[i].strokeColor = pal[i % 4], None
                else:
                    ch.lines[i].strokeColor, ch.lines[i].strokeWidth = pal[i % 4], 1.6
            if b["kind"] == "bar":
                ch.valueAxis.valueMin = min(0, *[v for s in b["series"] for v in s["values"]])
                ch.groupSpacing = 6
            d.add(ch)
            if len(b["series"]) > 1:
                lg = Legend()
                lg.x, lg.y, lg.fontSize, lg.alignment, lg.columnMaximum, lg.deltax, lg.dx, lg.dy, lg.strokeColor = 48, 168, 8, "right", 1, 90, 7, 7, None
                lg.colorNamePairs = [(pal[i % 4], clean(s["name"])) for i, s in enumerate(b["series"])]
                d.add(lg)
            flow.append(KeepTogether([Paragraph(clean(b["title"]), h2), d]))
    flow += [Spacer(1, 4 * mm), *[Paragraph(clean(x), small) for x in r["basis"]]]
    out = io.BytesIO()

    def foot(c: Any, doc: Any) -> None:
        c.setFont("Helvetica", 7.5)
        c.setFillColor(soft)
        c.drawRightString(A4[0] - 20 * mm, 10 * mm, str(doc.page))

    SimpleDocTemplate(out, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm, title=r["title"]).build(flow, onFirstPage=foot, onLaterPages=foot)
    return out.getvalue()


def zip_files(files: dict[str, bytes]) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for n, b in files.items():
            z.writestr(n, b)
    return out.getvalue()


