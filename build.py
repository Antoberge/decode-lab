#!/usr/bin/env python3
"""Fabrique le site DECODE dans docs/ (dossier servi par GitHub Pages).

    python3 build.py             site public : docs/
    python3 build.py --apercu    même site en une seule page : apercu/index.html

Lit contenu/site.json, contenu/notes.json, contenu/equipe.json et, si site.json le demande, contenu/a-paraitre.json.
Bibliothèque standard uniquement.
"""
import csv
import html
import io
import json
import re
import shutil
import sys
from datetime import date
from pathlib import Path

ICI = Path(__file__).resolve().parent
APERCU = "--apercu" in sys.argv
SORTIE = ICI / ("apercu" if APERCU else "docs")
SITE = json.loads((ICI / "contenu/site.json").read_text(encoding="utf-8"))
NOTES = sorted(json.loads((ICI / "contenu/notes.json").read_text(encoding="utf-8")), key=lambda n: n["date"], reverse=True)
EQUIPE = json.loads((ICI / "contenu/equipe.json").read_text(encoding="utf-8"))
A_PARAITRE = json.loads((ICI / "contenu/a-paraitre.json").read_text(encoding="utf-8")) if APERCU or SITE["annoncer_a_paraitre"] else []
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
BASE = SITE["adresse"].rstrip("/")


# ---------- texte ----------

def typo(s):
    """Apostrophes courbes et espaces insécables à la française."""
    s = s.replace("'", "’").replace("« ", "«\u00a0")
    s = re.sub(r" ([;:!?»%])", "\u00a0\\1", s)
    return re.sub(r"n° (\d)", "n°\u00a0\\1", s)


def t(s):
    return html.escape(typo(s), quote=False)


def attr(s):
    return html.escape(typo(s), quote=True)


def nombre(x, f=None):
    s = f"{abs(x):.{f['decimales']}f}" if f and "decimales" in f else str(abs(x))
    signe = "−" if x < 0 else "+" if x > 0 and f and f["type"] == "ecarts" else ""
    return signe + s.replace(".", ",")


def jour(iso):
    d = date.fromisoformat(iso)
    return f"{'1er' if d.day == 1 else d.day} {MOIS[d.month - 1]} {d.year}"


def date_note(n):
    return n.get("quand") or jour(n["date"])


def liste(noms):
    return noms[0] if len(noms) == 1 else ", ".join(noms[:-1]) + " et " + noms[-1]


def auteurs(n):
    return liste([a["nom"] if isinstance(a, dict) else a for a in n["auteurs"]])


# ---------- figures : HTML et SVG fixes, sans JavaScript, lisibles sur téléphone ----------

def legende(series):
    return '<ul class="legende">' + "".join(f'<li class="{s["couleur"]}">{t(s["nom"])}</li>' for s in series) + "</ul>"


def barres(f, series):
    haut = max(v for s in series for v in s["valeurs"])
    lignes = ""
    for i, c in enumerate(f["categories"]):
        b = "".join(f'<div class="barre {s["couleur"]}"><i style="width:{s["valeurs"][i] / haut * 88:.1f}%"></i><b>{nombre(s["valeurs"][i])}</b></div>' for s in series)
        lignes += f'<div class="rang"><span>{t(c)}</span><div>{b}</div></div>'
    return legende(series) + f'<div class="barres">{lignes}</div>'


def ecarts(f, series):
    """Une série de part et d'autre de zéro."""
    v = series[0]["valeurs"]
    m = max(abs(x) for x in v)
    rangs = ""
    for c, x in zip(f["categories"], v):
        cote = "plus" if x >= 0 else "moins"
        rangs += f'<div class="rang"><span>{t(c)}</span><div class="axe0"><div class="barre {cote} {series[0]["couleur"]}"><i style="width:{abs(x) / m * 62:.1f}%"></i><b>{nombre(x, f)}</b></div></div></div>'
    return f'<div class="barres">{rangs}</div>'


def lignes(f, series):
    bas, haut = f["bornes"]
    n = len(f["categories"]) - 1
    y = lambda v: (haut - v) / (haut - bas) * 100
    traits = "".join(f'<line x1="0" x2="100" y1="{y(r):.2f}" y2="{y(r):.2f}"/>' for r in f["reperes"])
    chemins = "".join(f'<polyline class="{s["couleur"]}" points="' + " ".join(f"{i / n * 100:.2f},{y(v):.2f}" for i, v in enumerate(s["valeurs"])) + '"/>' for s in series)
    reperes = "".join(f'<span style="top:{y(r):.2f}%">{r}</span>' for r in f["reperes"])
    debuts = "".join(f'<b class="{s["couleur"]}" style="top:{y(s["valeurs"][0]):.2f}%">{nombre(s["valeurs"][0])}</b>' for s in series)
    fins = "".join(f'<span class="{s["couleur"]}" style="top:{y(s["valeurs"][-1]):.2f}%"><b>{nombre(s["valeurs"][-1])}</b> <em>{t(s["nom"])}</em></span>' for s in series)
    dates = "".join(f'<span style="left:{i / n * 100:.2f}%">{t(c)}</span>' for i, c in enumerate(f["categories"]))
    return (f'{legende(series)}<div class="courbes"><div class="axe">{reperes}</div><div class="debuts">{debuts}</div><div class="cadre">'
            f'<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">{traits}{chemins}</svg><div class="dates">{dates}</div></div><div class="fins">{fins}</div></div>')


def tableau(f):
    tetes = "".join(f'<th scope="col">{t(s["nom"])}</th>' for s in f["series"])
    corps = "".join(f'<tr><th scope="row">{t(c)}</th>' + "".join(f'<td>{nombre(s["valeurs"][i], f)}</td>' for s in f["series"]) + "</tr>" for i, c in enumerate(f["categories"]))
    return f'<div class="defile"><table><thead><tr><td></td>{tetes}</tr></thead><tbody>{corps}</tbody></table></div>'


def dessin(f, series=None):
    series = series or f["series"]
    return {"barres": barres, "lignes": lignes, "ecarts": ecarts}[f["type"]](f, series)


def figure(n, k, f):
    donnees = "" if APERCU else f'<p><a href="figure-{k}.csv" download>Télécharger en CSV</a></p>'
    return (f'<figure><h3>{t(f["message"])}</h3><figcaption>{t(f["titre"])}</figcaption>{dessin(f)}'
            f'<p class="sources">{t(f["note"])}</p><details><summary>Voir les données</summary>{tableau(f)}{donnees}</details></figure>')


# ---------- pages ----------

def lien_note(n, racine):
    return f'#{n["slug"]}' if APERCU else f'{racine}notes/{n["slug"]}/'


def lien_equipe(racine):
    return "#equipe" if APERCU else f"{racine}equipe/"


def sigle():
    """Ce que veut dire DECODE ; dans la maquette, la place est signalée tant que contenu/site.json ne le dit pas."""
    if SITE["sigle"]:
        initiales = re.sub(r"([A-ZÉ])", r"<i>\1</i>", t(SITE["sigle"]))
        return f'<p class="sigle"><b>{t(SITE["nom"])}</b> {initiales}</p>'
    return f'<p class="sigle"><b>{t(SITE["nom"])}</b> <mark>signification du sigle à compléter</mark></p>' if APERCU else ""


def entete(racine):
    a = "#accueil" if APERCU else (racine or "./")
    p = "" if APERCU else racine
    bandeau = f'<p class="maquette">{t(SITE["bandeau"])}</p>' if SITE["bandeau"] else ""
    return (f'{bandeau}<header><div class="large"><a class="marque" href="{a}">{t(SITE["nom"])}</a>'
            f'<nav aria-label="Menu"><a href="{p}#publications">Publications</a><a href="{lien_equipe(racine)}">Équipe</a><a href="{p}#a-propos">À propos</a></nav></div></header>')


def pied(racine):
    return (f'<footer><div class="large"><div class="logos"><img src="{racine}logos/hec-paris.png" alt="HEC Paris" width="480" height="215">'
            f'<img src="{racine}logos/cepremap.svg" alt="CEPREMAP" width="850" height="87"></div><p>{t(SITE["avertissement"])}</p></div></footer>')


def accueil(racine=""):
    n = NOTES[0]
    c = n["figure_accueil"]
    f = n["figures"][c["figure"] - 1]
    une = (f'<section class="une"><div class="large"><div><p class="etiquette">Dernière publication, {date_note(n)}</p>'
           f'<h2><a href="{lien_note(n, racine)}">{t(n["titre"])}</a></h2><p class="resume">{t(n["resume"])}</p><p class="auteurs">{t(auteurs(n))}</p>'
           f'<p class="actions"><a class="bouton" href="{lien_note(n, racine)}">Lire l’essentiel</a><a href="{n["pdf"]}">PDF, {n["pages"]} pages</a></p></div>'
           f'<figure><h3>{t(f["message"])}</h3><figcaption>{t(f["titre"])}</figcaption>{dessin(f, [f["series"][i] for i in c["series"]])}'
           f'<p class="sources">{t("Source : " + f["note"].split("Source : ")[1])}</p></figure></div></section>')
    rangs = "".join(f'<li class="attente"><p class="quand">{t(a["quand"])}<br>À paraître</p><div><h3>{t(a["titre"])}</h3><p>{t(a["sous_titre"])}</p><p class="auteurs">{t(auteurs(a))}</p></div></li>' for a in A_PARAITRE)
    rangs += "".join(f'<li><p class="quand">{date_note(x)}</p><div><h3><a href="{lien_note(x, racine)}">{t(x["titre"])}</a></h3><p>{t(x["sous_titre"])}</p><p class="auteurs">{t(auteurs(x))}</p></div>'
                     f'<p class="acces"><a href="{lien_note(x, racine)}">L’essentiel</a><a href="{x["pdf"]}">PDF</a></p></li>' for x in NOTES)
    return (f'<main><section class="titre large"><h1>{t(SITE["titre"])}</h1>{sigle()}</section>{une}'
            f'<section class="large liste" id="publications"><h2>Publications</h2><ul>{rangs}</ul></section>'
            f'<section class="propos" id="a-propos"><div class="large"><h2>À propos</h2><div>{"".join(f"<p>{t(p)}</p>" for p in SITE["a_propos"])}</div></div></section></main>')


def page_equipe(racine="../"):
    def fiche(m):
        return (f'<li><img src="{racine}photos/{m["photo"]}" alt="Portrait de {attr(m["nom"])}" width="560" height="560"><div><h2>{t(m["nom"])}</h2><p class="role">{t(m["role"])}</p>'
                f'<p>{t(m["bio"])}</p><p class="acces"><a href="{m["page"]}">Page personnelle</a><a href="mailto:{m["email"]}">{m["email"]}</a></p></div></li>')
    return f'<main class="equipe"><div class="large titre"><h1>Équipe</h1></div><ul class="large">{"".join(map(fiche, EQUIPE))}</ul></main>'


def bibtex(n):
    cle = re.sub(r"\W", "", n["auteurs"][0]["nom"].split()[-1].lower()) + n["date"][:4] + n["slug"].split("-")[0]
    b = n["bibtex"]
    noms = " and ".join(f'{" ".join(a["nom"].split()[1:])}, {a["nom"].split()[0]}' for a in n["auteurs"])
    return (f'@{b["type"]}{{{cle},\n  author = {{{noms}}},\n  title = {{{typo(n["titre"])}}},\n  institution = {{{b["institution"]}}},\n'
            f'  number = {{{b["number"]}}},\n  year = {{{n["date"][:4]}}},\n  month = {{{int(n["date"][5:7])}}},\n  url = {{{n["pdf"]}}}\n}}')


def page_note(n, racine="../../"):
    points = "".join(f"<li><b>{t(a)}</b> {t(b)}</li>" for a, b in n["a_retenir"])
    figs = "".join(figure(n, k, f) for k, f in enumerate(n["figures"], 1))
    noms = "".join(f'<li><b>{t(a["nom"])}</b><br>{t(a["affiliation"])}</li>' for a in n["auteurs"])
    ext = f'<a href="{n["page_externe"]["url"]}">{t(n["page_externe"]["nom"])}</a>' if n.get("page_externe") else ""
    retour = "#publications" if APERCU else f"{racine}#publications"
    return (f'<main class="note"><div class="large tete"><p class="etiquette"><a href="{retour}">Publications</a></p><h1>{t(n["titre"])}</h1><p class="sous">{t(n["sous_titre"])}</p>'
            f'<p class="auteurs">{t(auteurs(n))}</p><p class="quand">{date_note(n)}. {t(n["serie"])}</p>'
            f'<p class="actions"><a class="bouton" href="{n["pdf"]}">Lire la note en PDF</a><span>{n["pages"]} pages</span>{ext}</p></div>'
            f'<div class="large corps"><article><section class="retenir"><h2>À retenir</h2><ol>{points}</ol></section><h2 class="inter">Figures principales</h2>{figs}</article>'
            f'<aside><div><h2>Auteurs</h2><ul>{noms}</ul></div>'
            f'<div><h2>Citer cette note</h2><p id="cit-{n["slug"]}">{t(n["citation"])}</p><p class="copies"><button type="button" data-copie="cit-{n["slug"]}">Copier la citation</button>'
            f'<button type="button" data-copie="bib-{n["slug"]}">Copier le BibTeX</button></p><pre id="bib-{n["slug"]}" hidden>{html.escape(bibtex(n))}</pre></div></aside></div></main>')


COPIE = """for(const b of document.querySelectorAll('[data-copie]'))b.addEventListener('click',async()=>{const l=b.textContent;try{await navigator.clipboard.writeText(document.getElementById(b.dataset.copie).textContent);b.textContent='Copié'}catch{document.getElementById(b.dataset.copie).hidden=false;b.textContent='À copier ci-dessous'}setTimeout(()=>b.textContent=l,2000)});"""


def gabarit(titre, description, corps, racine, tete="", script=COPIE):
    return (f'<!DOCTYPE html>\n<html lang="fr"><head><meta charset="utf-8"><title>{attr(titre)}</title>\n{tete}<meta name="viewport" content="width=device-width,initial-scale=1">\n'
            f'<meta name="description" content="{attr(description)}">\n<link rel="stylesheet" href="{racine}style.css"></head>\n<body>{corps}\n<script>{script}</script></body></html>\n')


def meta(titre, description, chemin, n=None):
    m = [] if SITE["visible_moteurs"] else ['<meta name="robots" content="noindex">']
    m += [f'<meta property="og:title" content="{attr(titre)}">', f'<meta property="og:description" content="{attr(description)}">',
          f'<meta property="og:site_name" content="{SITE["nom"]}">', '<meta property="og:locale" content="fr_FR">', f'<meta property="og:type" content="{"article" if n else "website"}">']
    if BASE:
        m += [f'<link rel="canonical" href="{BASE}/{chemin}">', f'<meta property="og:url" content="{BASE}/{chemin}">', f'<link rel="alternate" type="application/rss+xml" title="{SITE["nom"]}" href="{BASE}/flux.xml">']
    if n:  # balises lues par Google Scholar et Zotero
        m += [f'<meta name="citation_title" content="{attr(n["titre"])}">'] + [f'<meta name="citation_author" content="{attr(a["nom"])}">' for a in n["auteurs"]]
        m += [f'<meta name="citation_publication_date" content="{n["date"].replace("-", "/")}">', f'<meta name="citation_technical_report_institution" content="{attr(n["bibtex"]["institution"])}">',
              f'<meta name="citation_technical_report_number" content="{n["bibtex"]["number"]}">', f'<meta name="citation_pdf_url" content="{n["pdf"]}">']
    return "\n".join(m) + "\n"


def ecrire(chemin, contenu):
    p = SORTIE / chemin
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(contenu, encoding="utf-8")


def fabriquer():
    if SORTIE.exists():
        shutil.rmtree(SORTIE)
    SORTIE.mkdir()
    shutil.copy(ICI / "gabarit/style.css", SORTIE)
    for d in ("polices", "logos", "photos"):
        shutil.copytree(ICI / "gabarit" / d, SORTIE / d)
    if APERCU:
        corps = entete("") + f'<div class="vue" id="vue-accueil">{accueil()}</div>' + "".join(f'<div class="vue" id="vue-{n["slug"]}" hidden>{page_note(n, "")}</div>' for n in NOTES) + f'<div class="vue" id="vue-equipe" hidden>{page_equipe("")}</div>' + pied("")
        navigation = "const va=()=>{const h=location.hash.slice(1),v=document.getElementById('vue-'+h)||document.getElementById('vue-accueil');for(const x of document.querySelectorAll('.vue'))x.hidden=x!==v;const c=h&&!document.getElementById('vue-'+h)&&document.getElementById(h);c?c.scrollIntoView():scrollTo(0,0)};addEventListener('hashchange',va);va();"
        tete = '<meta name="claude:search" content="Site DECODE en une page : une page d’accueil avec la dernière publication et son graphique, la liste des notes, une présentation, une page d’équipe avec photos et biographies, et une page par note avec cinq points à retenir, deux figures, le PDF et la citation. Fond blanc, titres prune en Palatino, accents ocre.">\n'
        ecrire("index.html", gabarit("Site DECODE", SITE["description"], corps, "", tete, COPIE + navigation))
        return
    ecrire(".nojekyll", "")
    ecrire("index.html", gabarit(f'{SITE["nom"]}, {SITE["titre"][0].lower() + SITE["titre"][1:]}', SITE["description"], entete("") + accueil() + pied(""), "", meta(SITE["nom"], SITE["description"], "")))
    ecrire("equipe/index.html", gabarit(f'Équipe | {SITE["nom"]}', f'Les membres de {SITE["nom"]}.', entete("../") + page_equipe() + pied("../"), "../", meta(f'Équipe de {SITE["nom"]}', f'Les membres de {SITE["nom"]}.', "equipe/")))
    if not SITE["sigle"]:
        print("À compléter avant la mise en ligne : « sigle » dans contenu/site.json")
    for n in NOTES:
        c = f'notes/{n["slug"]}/'
        ecrire(c + "index.html", gabarit(f'{n["titre"]} | {SITE["nom"]}', n["resume"], entete("../../") + page_note(n) + pied("../../"), "../../", meta(n["titre"], n["resume"], c, n)))
        for k, f in enumerate(n["figures"], 1):
            s = io.StringIO()
            w = csv.writer(s, lineterminator="\n")
            w.writerow([""] + [x["nom"] for x in f["series"]])
            w.writerows([c2] + [x["valeurs"][i] for x in f["series"]] for i, c2 in enumerate(f["categories"]))
            ecrire(f"{c}figure-{k}.csv", "\ufeff" + s.getvalue())
    if BASE:
        urls = ["", "equipe/"] + [f'notes/{n["slug"]}/' for n in NOTES]
        ecrire("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(f"<url><loc>{BASE}/{u}</loc></url>" for u in urls) + "</urlset>\n")
        from email.utils import format_datetime
        from datetime import datetime, timezone
        items = "".join(f'<item><title>{t(n["titre"])}</title><link>{BASE}/notes/{n["slug"]}/</link><guid>{BASE}/notes/{n["slug"]}/</guid><pubDate>{format_datetime(datetime.fromisoformat(n["date"]).replace(tzinfo=timezone.utc))}</pubDate><description>{t(n["resume"])}</description></item>' for n in NOTES)
        ecrire("flux.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>{SITE["nom"]}</title><link>{BASE}/</link><description>{t(SITE["description"])}</description>{items}</channel></rss>\n')


fabriquer()
print(SORTIE.name, ":", len(NOTES), "note(s) publiée(s),", len(A_PARAITRE), "à paraître")
