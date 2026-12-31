"""Finds real books and papers in open catalogues. Only the search words are sent."""

import json
from typing import Any
from urllib.parse import quote, urlencode

from .http import get, many


def _books(q: str) -> list[dict[str, Any]]:
    url = "https://openlibrary.org/search.json?" + urlencode({"q": q, "limit": 8, "fields": "key,title,author_name,first_publish_year,number_of_pages_median"})
    out = []
    for d in json.loads(get(url, 15)).get("docs", []):
        if d.get("title") and str(d.get("key", "")).startswith("/works/"):
            out.append({"kind": "book", "title": d["title"][:400], "authors": ", ".join(d.get("author_name") or [])[:300], "year": d.get("first_publish_year"), "url": f"https://openlibrary.org{d['key']}",
                        "identifier": d["key"][7:], "pages": d.get("number_of_pages_median"), "verified_by": "Open Library"})
    return out


def _papers(q: str) -> list[dict[str, Any]]:
    url = "https://api.crossref.org/works?" + urlencode({"query.bibliographic": q, "rows": 8, "select": "DOI,title,author,issued,type,container-title"})
    out = []
    for d in json.loads(get(url, 15)).get("message", {}).get("items", []):
        if not d.get("title") or not d.get("DOI"):
            continue
        names = [" ".join(x for x in (a.get("given"), a.get("family")) if x) or a.get("name", "") for a in d.get("author", [])]
        year = ((d.get("issued") or {}).get("date-parts") or [[None]])[0][0]
        out.append({"kind": "book" if d.get("type") in ("book", "monograph") else "paper", "title": d["title"][0][:400], "authors": ", ".join(n for n in names if n)[:300], "year": year,
                    "url": f"https://doi.org/{quote(d['DOI'], safe='/')}", "identifier": d["DOI"][:120], "pages": None, "verified_by": "Crossref"})
    return out


def search(q: str) -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    failed = []
    for (label, _), r in many([("Open Library", _books), ("Crossref", _papers)], lambda j: j[1](q), 2):
        if isinstance(r, Exception):
            failed.append(label)
        else:
            items += r
    return {"items": items, "failed": failed}
