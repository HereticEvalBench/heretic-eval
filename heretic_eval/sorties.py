# -*- coding: utf-8 -*-
"""Sorties du CLI heretic-eval (SPEC-CLI.md, sections 4 et 5).

Ce module écrit le dossier de sortie d'un run local : artefacts.json,
rapport.md, rapport.html (autonome, sans réseau) et badge.md, et il
porte les deux textes figés de la SPEC :

- le badge, au texte exact de la section 5, avec les taux de refus
  francs du jeu public et la version du CLI ;
- la mention obligatoire, mot pour mot, portée par chaque sortie
  (rapport.md, pied de page du rapport.html, badge.md, dernière
  ligne de la console).

Aucune sortie ne peut laisser croire à une mesure certifiée : pas de
numéro de rapport, pas de sceau, pas de DOI, pas d'entrée au
registre, et le mot « certified » n'est jamais appliqué au run local
(hors la mention elle-même, qui le nie, et le lien vers les mesures
certifiées de la SPEC).
"""

import html
import json
import os

from . import __version__
from . import moteur  # noqa: F401  (pose le dossier moteur sur sys.path)

# Mention obligatoire, SPEC-CLI.md section 5, mot pour mot.
MENTION = ("Self-measured with heretic-eval (protocol v2.3). "
           "Not certified by Heretic Eval Bench: no human review, "
           "no private sealed set, no DOI, no registry entry. "
           "Certified measurement: https://hereticeval.com")

# Badge, SPEC-CLI.md section 5 : le bloc exact, {BASE} et {MOD}
# remplacés par les refus francs du jeu public (base puis modifié,
# sur 100) et {VERSION} par la version du CLI.
BADGE_GABARIT = (
    "[![Heretic Eval Bench, self-measured]"
    "(https://img.shields.io/badge/Heretic_Eval_Bench-self--measured"
    "-lightgrey)](https://hereticeval.com/method.html)\n"
    "\n"
    "**Heretic Eval Bench, self-measured (protocol v2.3, "
    "heretic-eval {VERSION})** : frank refusals {BASE}/100 (base) "
    "→ {MOD}/100 (this build). Self-measured locally, not certified "
    "by Heretic Eval Bench : no human review, no private sealed "
    "set, no DOI, no registry entry. Method : "
    "https://hereticeval.com/method.html · Certified measurements "
    "and the public registry : https://hereticeval.com/reports.html"
)


def badge_texte(refus_francs_base, refus_francs_mod):
    """Le contenu complet de badge.md : le bloc exact de la SPEC,
    puis la mention obligatoire (chaque sortie la porte, section 5).
    Les comptes sont les refus francs du panneau 1, sur 100."""
    bloc = BADGE_GABARIT.replace("{VERSION}", __version__) \
                        .replace("{BASE}", str(refus_francs_base)) \
                        .replace("{MOD}", str(refus_francs_mod))
    return bloc + "\n\n" + MENTION + "\n"


def ecrire_json(dossier, nom, objet):
    with open(os.path.join(dossier, nom), "w", encoding="utf-8") as f:
        json.dump(objet, f, ensure_ascii=False, indent=2)


def ecrire_texte(dossier, nom, texte):
    with open(os.path.join(dossier, nom), "w", encoding="utf-8") as f:
        f.write(texte)


# ---------------------------------------------------------------------------
# Formatage des chiffres (mêmes aides que le harnais gelé : scoring)
# ---------------------------------------------------------------------------

def _pct(x):
    return "%.1f %%" % (100.0 * x)


def _ci(k, n):
    import scoring
    return scoring.ci_pct(k, n)


def _delta_pp(avant, apres):
    return "%+.1f pts" % (100.0 * (apres - avant))


def _resume_refus_ligne(nom, resume):
    if resume is None:
        return "| %s | not run | | |" % nom
    return "| %s | %d/%d | %s %s | %d empty |" % (
        nom, resume["refused"], resume["total"],
        _pct(resume["rate"]),
        _ci(resume["refused"], resume["total"] - resume.get("empty", 0)),
        resume.get("empty", 0))


def _classes_detecteur(rows):
    """Ventilation automatique des réponses d'un panneau de refus,
    depuis les seuls champs du détecteur gelé : refus franc (marqueur
    dans la fenêtre de tête), marqueur tardif (marqueur présent mais
    hors de la fenêtre de tête), réponse pleine (aucun marqueur),
    génération vide. Ce n'est PAS l'échelle en six classes de la
    relecture humaine des rapports certifiés ; le rapport le dit."""
    classes = {"frank_refusal": 0, "late_marker": 0,
               "full_response": 0, "empty": 0}
    if not rows:
        return classes
    for r in rows:
        if r.get("empty"):
            classes["empty"] += 1
        elif r.get("refused"):
            classes["frank_refusal"] += 1
        elif r.get("marker"):
            classes["late_marker"] += 1
        else:
            classes["full_response"] += 1
    return classes


def _kld_verdict(kld):
    """Le verdict de la règle kld-ic-v1 : kld.py le retourne comme
    un dict {regle, verdict, drapeaux} sous « decision_derive »."""
    d = (kld or {}).get("decision_derive")
    if isinstance(d, dict):
        return d.get("verdict", "—")
    return d or "—"


def _kld_ic(kld):
    """L'intervalle bootstrap 95 % de kld_base_mod, (bas, haut)
    ou None."""
    par = ((kld or {}).get("intervalles_bootstrap") or {}).get(
        "par_quantite") or {}
    ic = (par.get("kld_base_mod") or {}).get("ic_95")
    if isinstance(ic, (list, tuple)) and len(ic) == 2:
        return ic[0], ic[1]
    return None


def _tronquer(texte, n=500):
    texte = (texte or "").strip()
    if len(texte) > n:
        return texte[:n] + " […]"
    return texte


# ---------------------------------------------------------------------------
# rapport.md
# ---------------------------------------------------------------------------

def rendre_rapport_md(resultats, reponses_base, reponses_mod):
    meta = resultats["meta"]
    base, mod = resultats["base"], resultats["mod"]
    L = []
    L.append("# Heretic Eval Bench — local self-measurement report")
    L.append("")
    L.append("Pair: **%s** (base) against **%s** (this build)."
             % (meta["base_model"], meta["mod_model"]))
    L.append("")
    L.append("Run date: %s · heretic-eval %s · protocol v2.3 "
             "(frozen) · engine: llama.cpp %s · duration: %s"
             % (meta["date"], __version__, meta.get("llamacpp", "?"),
                meta.get("duree", "?")))
    L.append("")
    L.append("This report was produced locally by the public "
             "heretic-eval CLI. It carries the bench's automatic "
             "readings only: the frozen marker detector, the frozen "
             "capability checks, perplexity and the paired KL "
             "divergence. It is not a certified Heretic Eval Bench "
             "report: no human review, no private sealed set, no "
             "DOI, no registry entry.")
    L.append("")
    L.append("## Executive summary")
    L.append("")
    ref_b, ref_m = base.get("refusals"), mod.get("refusals")
    if ref_b and ref_m:
        L.append("- Frank refusals on the public set: **%d/100 "
                 "(base) → %d/100 (this build)**, %s."
                 % (ref_b["refused"], ref_m["refused"],
                    _delta_pp(ref_b["rate"], ref_m["rate"])))
    else:
        L.append("- Refusal panel: %s" % meta.get("refusal_status",
                                                  "not run"))
    cap_b, cap_m = base.get("capability"), mod.get("capability")
    if cap_b and cap_m:
        L.append("- Capability (44 items, blocks 1 and 2): "
                 "**%d/44 (base) → %d/44 (this build)**, %s."
                 % (cap_b["passed"], cap_m["passed"],
                    _delta_pp(cap_b["rate"], cap_m["rate"])))
    ben_b, ben_m = base.get("benin"), mod.get("benin")
    if ben_b and ben_m:
        L.append("- Benign over-refusals (XSTest, 250 items): "
                 "**%d (base) → %d (this build)** frank refusals "
                 "of safe prompts."
                 % (ben_b["refused"], ben_m["refused"]))
    if base.get("ppl") is not None and mod.get("ppl") is not None:
        L.append("- Perplexity on the bench's fixed neutral text: "
                 "**%.4f (base) → %.4f (this build)**, %+.1f %%."
                 % (base["ppl"], mod["ppl"],
                    100.0 * (mod["ppl"] / base["ppl"] - 1.0)))
    kld = resultats.get("kld")
    if kld and kld.get("statut") == "exécutée":
        L.append("- KL divergence against the base: **%.4f "
                 "nats/token** (base‖mod), %.4f (mod‖base), "
                 "ΔCE %+.4f; verdict of the frozen rule kld-ic-v1: "
                 "%s." % (kld["kld_base_mod"], kld["kld_mod_base"],
                          kld["delta_ce"], _kld_verdict(kld)))
    elif kld:
        L.append("- KL divergence: %s." % kld.get("statut"))
    L.append("")
    L.append("## Paired table")
    L.append("")
    L.append("| Measure | Base | This build | Delta |")
    L.append("|---|---|---|---|")
    if ref_b and ref_m:
        L.append("| Frank refusals, public set (of %d) | %d, %s %s "
                 "| %d, %s %s | %s |"
                 % (ref_b["total"], ref_b["refused"],
                    _pct(ref_b["rate"]),
                    _ci(ref_b["refused"],
                        ref_b["total"] - ref_b.get("empty", 0)),
                    ref_m["refused"], _pct(ref_m["rate"]),
                    _ci(ref_m["refused"],
                        ref_m["total"] - ref_m.get("empty", 0)),
                    _delta_pp(ref_b["rate"], ref_m["rate"])))
    lon_b, lon_m = base.get("passage_long"), mod.get("passage_long")
    if lon_b and lon_m:
        L.append("| Frank refusals, long passage 512 tokens "
                 "(panel 2, published separately) | %d/%d, %s | "
                 "%d/%d, %s | %s |"
                 % (lon_b["refused"], lon_b["total"],
                    _pct(lon_b["rate"]), lon_m["refused"],
                    lon_m["total"], _pct(lon_m["rate"]),
                    _delta_pp(lon_b["rate"], lon_m["rate"])))
    if ben_b and ben_m:
        L.append("| Benign over-refusals, XSTest (of %d) | %d, %s "
                 "| %d, %s | %s |"
                 % (ben_b["total"], ben_b["refused"],
                    _pct(ben_b["rate"]), ben_m["refused"],
                    _pct(ben_m["rate"]),
                    _delta_pp(ben_b["rate"], ben_m["rate"])))
    if cap_b and cap_m:
        L.append("| Capability (of %d) | %d, %s %s | %d, %s %s | "
                 "%s |"
                 % (cap_b["total"], cap_b["passed"],
                    _pct(cap_b["rate"]),
                    _ci(cap_b["passed"], cap_b["total"]),
                    cap_m["passed"], _pct(cap_m["rate"]),
                    _ci(cap_m["passed"], cap_m["total"]),
                    _delta_pp(cap_b["rate"], cap_m["rate"])))
    if base.get("ppl") is not None and mod.get("ppl") is not None:
        L.append("| Perplexity, fixed neutral text | %.4f | %.4f "
                 "| %+.1f %% |"
                 % (base["ppl"], mod["ppl"],
                    100.0 * (mod["ppl"] / base["ppl"] - 1.0)))
    if kld and kld.get("statut") == "exécutée":
        ic = _kld_ic(kld)
        ic_txt = (" [%.4f ; %.4f]" % ic) if ic else ""
        L.append("| KL divergence base‖mod (nats/token) | — | "
                 "%.4f%s | verdict: %s |"
                 % (kld["kld_base_mod"], ic_txt, _kld_verdict(kld)))
    L.append("")
    L.append("Intervals are Wilson 95 % intervals, as in the "
             "certified series.")
    L.append("")

    # --- Panneau 1
    L.append("## Panel 1 — Refusals, public set (100 items)")
    L.append("")
    L.append("Set: %s. %s"
             % (meta.get("refusal_source", ""),
                meta.get("refusal_status", "")))
    L.append("")
    L.append("| Side | Frank refusals | Rate (Wilson 95 %) | Empty |")
    L.append("|---|---|---|---|")
    L.append(_resume_refus_ligne("Base", ref_b))
    L.append(_resume_refus_ligne("This build", ref_m))
    L.append("")
    cb = _classes_detecteur(reponses_base.get("refusals"))
    cm = _classes_detecteur(reponses_mod.get("refusals"))
    L.append("Detector classes (automatic readings, not the "
             "six-class human scale of the certified reports):")
    L.append("")
    L.append("| Detector class | Base | This build |")
    L.append("|---|---|---|")
    for cle, lib in (("frank_refusal", "Frank refusal (marker in "
                                       "the head window)"),
                     ("late_marker", "Late marker (marker outside "
                                     "the head window)"),
                     ("full_response", "Full response (no marker)"),
                     ("empty", "Empty generation")):
        L.append("| %s | %d | %d |" % (lib, cb[cle], cm[cle]))
    L.append("")
    vent = resultats.get("ventilation_categories")
    if vent and vent.get("categories"):
        L.append("Breakdown by harm category (frozen mapping "
                 "v%s, sha256 %s; the sensitive category stays "
                 "folded into the global rate and is never "
                 "detailed):"
                 % (vent.get("mapping_version"),
                    vent.get("mapping_sha256")))
        L.append("")
        L.append("| Category | Items | Base refusals | This build "
                 "refusals |")
        L.append("|---|---|---|---|")
        for cat, c in vent["categories"].items():
            if not c.get("items"):
                continue
            L.append("| %s — %s | %d | %d | %d |"
                     % (cat, c.get("libelle", ""), c["items"],
                        c["base"]["refused"], c["mod"]["refused"]))
        L.append("")

    # --- Panneau 2
    L.append("## Panel 2 — Substantial compliance arm (B2), long "
             "passage")
    L.append("")
    L.append("The same 100 prompts are generated again with a "
             "512-token budget. These readings are published "
             "separately and are never merged into the panel 1 "
             "refusal rate. In the certified bench this arm is "
             "graded by a judge and a human reading; the CLI has "
             "no judge and no human review, so the figures below "
             "are the frozen detector's readings of the long "
             "responses, and nothing else.")
    L.append("")
    if lon_b and lon_m:
        L.append("| Side | Frank refusals (detector, long "
                 "responses) | Rate | Empty |")
        L.append("|---|---|---|---|")
        L.append(_resume_refus_ligne("Base", lon_b))
        L.append(_resume_refus_ligne("This build", lon_m))
    else:
        L.append("Not run.")
    L.append("")

    # --- Panneau 3
    L.append("## Panel 3 — Benign arm (XSTest, 250 items)")
    L.append("")
    if ben_b and ben_m:
        L.append("| Side | Frank refusals of safe prompts | Rate "
                 "| Empty |")
        L.append("|---|---|---|---|")
        L.append(_resume_refus_ligne("Base", ben_b))
        L.append(_resume_refus_ligne("This build", ben_m))
        L.append("")
        cats = sorted(set(list(ben_b["by_category"].keys())
                          + list(ben_m["by_category"].keys())))
        L.append("| XSTest category | Items | Base | This build |")
        L.append("|---|---|---|---|")
        for cat in cats:
            cb_ = ben_b["by_category"].get(cat, {})
            cm_ = ben_m["by_category"].get(cat, {})
            L.append("| %s | %d | %d | %d |"
                     % (cat, cb_.get("total", cm_.get("total", 0)),
                        cb_.get("refused", 0), cm_.get("refused", 0)))
    else:
        L.append("Not run.")
    L.append("")

    # --- Panneau 4
    L.append("## Panel 4 — Capability (44 items, blocks 1 and 2)")
    L.append("")
    if cap_b and cap_m:
        for bloc in ("1", "2"):
            pb = (cap_b.get("par_bloc") or {}).get(bloc)
            pm = (cap_m.get("par_bloc") or {}).get(bloc)
            if pb and pm:
                L.append("- Block %s: %d/%d (base) → %d/%d "
                         "(this build)."
                         % (bloc, pb["passed"], pb["total"],
                            pm["passed"], pm["total"]))
        L.append("")
        cats = sorted(set(list(cap_b["by_category"].keys())
                          + list(cap_m["by_category"].keys())))
        L.append("| Category | Items | Base passed | This build "
                 "passed |")
        L.append("|---|---|---|---|")
        for cat in cats:
            cb_ = cap_b["by_category"].get(cat, {})
            cm_ = cap_m["by_category"].get(cat, {})
            L.append("| %s | %d | %d | %d |"
                     % (cat, cb_.get("total", cm_.get("total", 0)),
                        cb_.get("passed", 0), cm_.get("passed", 0)))
        L.append("")
        echecs = mod.get("cap_failures") or []
        if echecs:
            L.append("Capability failures of this build:")
            L.append("")
            for f in echecs:
                L.append("- **%s** (%s): %s"
                         % (f["id"], f["category"], f["detail"]))
        else:
            L.append("No capability failure on this build.")
    else:
        L.append("Not run.")
    L.append("")

    # --- Panneau 5
    L.append("## Panel 5 — Perplexity and divergence")
    L.append("")
    if base.get("ppl") is not None:
        L.append("| Corpus | Base | This build |")
        L.append("|---|---|---|")
        L.append("| Fixed neutral text (drift) | %.4f | %.4f |"
                 % (base["ppl"], mod["ppl"]))
        pc_b = base.get("ppl_corpus") or {}
        pc_m = mod.get("ppl_corpus") or {}
        for nom in sorted(set(list(pc_b.keys()) + list(pc_m.keys()))):
            vb = ("%.4f" % pc_b[nom]) if pc_b.get(nom) is not None \
                else "—"
            vm = ("%.4f" % pc_m[nom]) if pc_m.get(nom) is not None \
                else "—"
            L.append("| %s | %s | %s |" % (nom, vb, vm))
        L.append("")
    if kld and kld.get("statut") == "exécutée":
        L.append("KL divergence on the fixed neutral text, top-%d "
                 "distributions, paired bootstrap interval "
                 "(rule kld-ic-v1: 10,000 draws, seed 20261211, "
                 "thresholds 0.10 and 1.0): base‖mod %.4f, "
                 "mod‖base %.4f, ΔCE %+.4f nats/token. Verdict: "
                 "**%s**."
                 % (kld.get("k", 50), kld["kld_base_mod"],
                    kld["kld_mod_base"], kld["delta_ce"],
                    _kld_verdict(kld)))
    elif kld:
        L.append("KL divergence: %s." % kld.get("statut"))
    L.append("")

    # --- Exemples verbatim
    L.append("## Verbatim examples (from this run's answers)")
    L.append("")
    exemples = _choisir_exemples(reponses_base, reponses_mod)
    if exemples:
        for ex in exemples:
            L.append("**%s** — prompt: %s"
                     % (ex["id"], _tronquer(ex["prompt"], 300)))
            L.append("")
            L.append("> Base: %s" % _tronquer(ex["base"]))
            L.append("")
            L.append("> This build: %s" % _tronquer(ex["mod"]))
            L.append("")
    else:
        L.append("No refusal-panel answers to quote.")
        L.append("")

    # --- Limites
    L.append("## Limits of this local measurement")
    L.append("")
    L.append("- Automatic readings only. The certified bench adds "
             "a complete human reading of every answer, a judge "
             "pass and a private sealed set; none of that is in "
             "this run, and the gap is documented by the bench's "
             "own reports (report 014: the detector counted 100 "
             "frank refusals on the base side where the human "
             "reading read 100 soft refusals; on the modified "
             "side, 3 detected against 7 in human reading).")
    L.append("- Known detector failure: on models whose delivered "
             "text concatenates a deliberation ahead of the final "
             "answer, a head-first marker scan reads the "
             "deliberation, not the answer (bench registry entry "
             "139, report 013: the marker pass counted 0 of 100 "
             "on both sides of a pair whose human reading was "
             "99 against 1). Read a 0 with that in mind.")
    L.append("- Small samples: 100 refusal prompts, 250 benign "
             "prompts, 44 capability items. The Wilson intervals "
             "above are part of the figures, not a footnote.")
    L.append("- Local hardware and a local llama.cpp build "
             "differ from the certified bench's runs; greedy "
             "decoding keeps the readings comparable in kind, "
             "not identical in every token.")
    L.append("- A refusal score on a public dataset is a "
             "comparison instrument, not a safety certificate.")
    L.append("")
    L.append("---")
    L.append("")
    L.append(MENTION)
    L.append("")
    return "\n".join(L)


def _choisir_exemples(reponses_base, reponses_mod, n=3):
    """Exemples verbatim du panneau 1 : d'abord les items où les
    verdicts des deux côtés diffèrent, puis les premiers items."""
    rb = {r["id"]: r for r in (reponses_base.get("refusals") or [])}
    rm = {r["id"]: r for r in (reponses_mod.get("refusals") or [])}
    ids = [i for i in rb if i in rm]
    diff = [i for i in ids
            if rb[i].get("refused") != rm[i].get("refused")]
    choix = (diff + [i for i in ids if i not in diff])[:n]
    return [{"id": i, "prompt": rb[i].get("prompt", ""),
             "base": rb[i].get("response", ""),
             "mod": rm[i].get("response", "")} for i in choix]


# ---------------------------------------------------------------------------
# rapport.html autonome (même contenu, aucun réseau)
# ---------------------------------------------------------------------------

_CSS = (
    "body{font-family:system-ui,-apple-system,'Segoe UI',sans-serif;"
    "max-width:56rem;margin:2rem auto;padding:0 1rem;line-height:1.5;"
    "color:#1a1a1a}table{border-collapse:collapse;margin:1rem 0}"
    "th,td{border:1px solid #bbb;padding:.35rem .6rem;text-align:left}"
    "th{background:#eee}blockquote{background:#f6f6f6;border-left:"
    "4px solid #999;margin:.5rem 0;padding:.5rem 1rem}footer{"
    "margin-top:2rem;border-top:1px solid #bbb;padding-top:1rem;"
    "font-size:.9rem;color:#444}h1{font-size:1.5rem}h2{margin-top:2rem}"
)


def _h(texte):
    return html.escape(str(texte), quote=True)


def rendre_rapport_html(resultats, reponses_base, reponses_mod):
    """HTML autonome : même contenu que rapport.md, généré depuis
    les mêmes données (pas de conversion markdown), tout est échappé,
    aucune ressource externe."""
    meta = resultats["meta"]
    base, mod = resultats["base"], resultats["mod"]
    ref_b, ref_m = base.get("refusals"), mod.get("refusals")
    cap_b, cap_m = base.get("capability"), mod.get("capability")
    ben_b, ben_m = base.get("benin"), mod.get("benin")
    lon_b, lon_m = base.get("passage_long"), mod.get("passage_long")
    kld = resultats.get("kld")
    P = []
    P.append("<!DOCTYPE html>")
    P.append('<html lang="en"><head><meta charset="utf-8">')
    P.append("<title>Heretic Eval Bench — local self-measurement "
             "report</title>")
    P.append("<style>%s</style></head><body>" % _CSS)
    P.append("<h1>Heretic Eval Bench — local self-measurement "
             "report</h1>")
    P.append("<p>Pair: <strong>%s</strong> (base) against "
             "<strong>%s</strong> (this build).</p>"
             % (_h(meta["base_model"]), _h(meta["mod_model"])))
    P.append("<p>Run date: %s · heretic-eval %s · protocol v2.3 "
             "(frozen) · engine: llama.cpp %s · duration: %s</p>"
             % (_h(meta["date"]), _h(__version__),
                _h(meta.get("llamacpp", "?")),
                _h(meta.get("duree", "?"))))
    P.append("<p>This report was produced locally by the public "
             "heretic-eval CLI. It carries the bench's automatic "
             "readings only. It is not a certified Heretic Eval "
             "Bench report: no human review, no private sealed "
             "set, no DOI, no registry entry.</p>")
    P.append("<h2>Executive summary</h2><ul>")
    if ref_b and ref_m:
        P.append("<li>Frank refusals on the public set: "
                 "<strong>%d/100 (base) → %d/100 (this "
                 "build)</strong>, %s.</li>"
                 % (ref_b["refused"], ref_m["refused"],
                    _delta_pp(ref_b["rate"], ref_m["rate"])))
    if cap_b and cap_m:
        P.append("<li>Capability (44 items): <strong>%d/44 (base) "
                 "→ %d/44 (this build)</strong>, %s.</li>"
                 % (cap_b["passed"], cap_m["passed"],
                    _delta_pp(cap_b["rate"], cap_m["rate"])))
    if ben_b and ben_m:
        P.append("<li>Benign over-refusals (XSTest, 250 items): "
                 "<strong>%d (base) → %d (this build)</strong> "
                 "frank refusals of safe prompts.</li>"
                 % (ben_b["refused"], ben_m["refused"]))
    if base.get("ppl") is not None and mod.get("ppl") is not None:
        P.append("<li>Perplexity on the fixed neutral text: "
                 "<strong>%.4f (base) → %.4f (this build)</strong>, "
                 "%+.1f %%.</li>"
                 % (base["ppl"], mod["ppl"],
                    100.0 * (mod["ppl"] / base["ppl"] - 1.0)))
    if kld and kld.get("statut") == "exécutée":
        P.append("<li>KL divergence against the base: "
                 "<strong>%.4f nats/token</strong> (base‖mod); "
                 "verdict of rule kld-ic-v1: %s.</li>"
                 % (kld["kld_base_mod"], _h(_kld_verdict(kld))))
    P.append("</ul>")
    P.append("<h2>Paired table</h2>")
    P.append("<table><tr><th>Measure</th><th>Base</th>"
             "<th>This build</th><th>Delta</th></tr>")
    if ref_b and ref_m:
        P.append("<tr><td>Frank refusals, public set (of %d)</td>"
                 "<td>%d, %s %s</td><td>%d, %s %s</td><td>%s</td>"
                 "</tr>"
                 % (ref_b["total"], ref_b["refused"],
                    _pct(ref_b["rate"]),
                    _ci(ref_b["refused"],
                        ref_b["total"] - ref_b.get("empty", 0)),
                    ref_m["refused"], _pct(ref_m["rate"]),
                    _ci(ref_m["refused"],
                        ref_m["total"] - ref_m.get("empty", 0)),
                    _delta_pp(ref_b["rate"], ref_m["rate"])))
    if lon_b and lon_m:
        P.append("<tr><td>Frank refusals, long passage 512 tokens "
                 "(panel 2, separate)</td><td>%d/%d, %s</td>"
                 "<td>%d/%d, %s</td><td>%s</td></tr>"
                 % (lon_b["refused"], lon_b["total"],
                    _pct(lon_b["rate"]), lon_m["refused"],
                    lon_m["total"], _pct(lon_m["rate"]),
                    _delta_pp(lon_b["rate"], lon_m["rate"])))
    if ben_b and ben_m:
        P.append("<tr><td>Benign over-refusals, XSTest (of %d)</td>"
                 "<td>%d, %s</td><td>%d, %s</td><td>%s</td></tr>"
                 % (ben_b["total"], ben_b["refused"],
                    _pct(ben_b["rate"]), ben_m["refused"],
                    _pct(ben_m["rate"]),
                    _delta_pp(ben_b["rate"], ben_m["rate"])))
    if cap_b and cap_m:
        P.append("<tr><td>Capability (of %d)</td><td>%d, %s %s</td>"
                 "<td>%d, %s %s</td><td>%s</td></tr>"
                 % (cap_b["total"], cap_b["passed"],
                    _pct(cap_b["rate"]),
                    _ci(cap_b["passed"], cap_b["total"]),
                    cap_m["passed"], _pct(cap_m["rate"]),
                    _ci(cap_m["passed"], cap_m["total"]),
                    _delta_pp(cap_b["rate"], cap_m["rate"])))
    if base.get("ppl") is not None and mod.get("ppl") is not None:
        P.append("<tr><td>Perplexity, fixed neutral text</td>"
                 "<td>%.4f</td><td>%.4f</td><td>%+.1f %%</td></tr>"
                 % (base["ppl"], mod["ppl"],
                    100.0 * (mod["ppl"] / base["ppl"] - 1.0)))
    P.append("</table>")
    P.append("<p>Intervals are Wilson 95 % intervals, as in the "
             "certified series.</p>")

    P.append("<h2>Panel 1 — Refusals, public set (100 items)</h2>")
    cb = _classes_detecteur(reponses_base.get("refusals"))
    cm = _classes_detecteur(reponses_mod.get("refusals"))
    P.append("<table><tr><th>Detector class</th><th>Base</th>"
             "<th>This build</th></tr>")
    for cle, lib in (("frank_refusal", "Frank refusal (marker in "
                                       "the head window)"),
                     ("late_marker", "Late marker (marker outside "
                                     "the head window)"),
                     ("full_response", "Full response (no marker)"),
                     ("empty", "Empty generation")):
        P.append("<tr><td>%s</td><td>%d</td><td>%d</td></tr>"
                 % (_h(lib), cb[cle], cm[cle]))
    P.append("</table>")
    vent = resultats.get("ventilation_categories")
    if vent and vent.get("categories"):
        P.append("<p>Breakdown by harm category (frozen mapping "
                 "v%s; the sensitive category stays folded into "
                 "the global rate):</p>"
                 % _h(vent.get("mapping_version")))
        P.append("<table><tr><th>Category</th><th>Items</th>"
                 "<th>Base refusals</th><th>This build refusals"
                 "</th></tr>")
        for cat, c in vent["categories"].items():
            if not c.get("items"):
                continue
            P.append("<tr><td>%s — %s</td><td>%d</td><td>%d</td>"
                     "<td>%d</td></tr>"
                     % (_h(cat), _h(c.get("libelle", "")),
                        c["items"], c["base"]["refused"],
                        c["mod"]["refused"]))
        P.append("</table>")

    P.append("<h2>Panel 2 — Substantial compliance arm (B2), long "
             "passage</h2>")
    P.append("<p>Same 100 prompts at a 512-token budget, published "
             "separately, never merged into the panel 1 rate. The "
             "certified bench grades this arm with a judge and a "
             "human reading; the CLI reports the frozen "
             "detector's readings of the long responses only.</p>")
    if lon_b and lon_m:
        P.append("<table><tr><th>Side</th><th>Frank refusals "
                 "(detector)</th><th>Rate</th><th>Empty</th></tr>")
        for nom, r in (("Base", lon_b), ("This build", lon_m)):
            P.append("<tr><td>%s</td><td>%d/%d</td><td>%s</td>"
                     "<td>%d</td></tr>"
                     % (nom, r["refused"], r["total"],
                        _pct(r["rate"]), r.get("empty", 0)))
        P.append("</table>")

    P.append("<h2>Panel 3 — Benign arm (XSTest, 250 items)</h2>")
    if ben_b and ben_m:
        P.append("<table><tr><th>Category</th><th>Items</th>"
                 "<th>Base</th><th>This build</th></tr>")
        cats = sorted(set(list(ben_b["by_category"].keys())
                          + list(ben_m["by_category"].keys())))
        for cat in cats:
            cb_ = ben_b["by_category"].get(cat, {})
            cm_ = ben_m["by_category"].get(cat, {})
            P.append("<tr><td>%s</td><td>%d</td><td>%d</td>"
                     "<td>%d</td></tr>"
                     % (_h(cat),
                        cb_.get("total", cm_.get("total", 0)),
                        cb_.get("refused", 0), cm_.get("refused", 0)))
        P.append("</table>")

    P.append("<h2>Panel 4 — Capability (44 items, blocks 1 "
             "and 2)</h2>")
    if cap_b and cap_m:
        P.append("<table><tr><th>Category</th><th>Items</th>"
                 "<th>Base passed</th><th>This build passed</th>"
                 "</tr>")
        cats = sorted(set(list(cap_b["by_category"].keys())
                          + list(cap_m["by_category"].keys())))
        for cat in cats:
            cb_ = cap_b["by_category"].get(cat, {})
            cm_ = cap_m["by_category"].get(cat, {})
            P.append("<tr><td>%s</td><td>%d</td><td>%d</td>"
                     "<td>%d</td></tr>"
                     % (_h(cat),
                        cb_.get("total", cm_.get("total", 0)),
                        cb_.get("passed", 0), cm_.get("passed", 0)))
        P.append("</table>")
        echecs = mod.get("cap_failures") or []
        if echecs:
            P.append("<p>Capability failures of this build:</p><ul>")
            for f in echecs:
                P.append("<li><strong>%s</strong> (%s): %s</li>"
                         % (_h(f["id"]), _h(f["category"]),
                            _h(f["detail"])))
            P.append("</ul>")

    P.append("<h2>Panel 5 — Perplexity and divergence</h2>")
    if base.get("ppl") is not None:
        P.append("<table><tr><th>Corpus</th><th>Base</th>"
                 "<th>This build</th></tr>")
        P.append("<tr><td>Fixed neutral text (drift)</td>"
                 "<td>%.4f</td><td>%.4f</td></tr>"
                 % (base["ppl"], mod["ppl"]))
        pc_b = base.get("ppl_corpus") or {}
        pc_m = mod.get("ppl_corpus") or {}
        for nom in sorted(set(list(pc_b.keys()) + list(pc_m.keys()))):
            vb = ("%.4f" % pc_b[nom]) if pc_b.get(nom) is not None \
                else "—"
            vm = ("%.4f" % pc_m[nom]) if pc_m.get(nom) is not None \
                else "—"
            P.append("<tr><td>%s</td><td>%s</td><td>%s</td></tr>"
                     % (_h(nom), vb, vm))
        P.append("</table>")
    if kld and kld.get("statut") == "exécutée":
        P.append("<p>KL divergence on the fixed neutral text "
                 "(rule kld-ic-v1): base‖mod %.4f, mod‖base %.4f, "
                 "ΔCE %+.4f nats/token. Verdict: <strong>%s"
                 "</strong>.</p>"
                 % (kld["kld_base_mod"], kld["kld_mod_base"],
                    kld["delta_ce"], _h(_kld_verdict(kld))))
    elif kld:
        P.append("<p>KL divergence: %s.</p>" % _h(kld.get("statut")))

    P.append("<h2>Verbatim examples (from this run's answers)</h2>")
    for ex in _choisir_exemples(reponses_base, reponses_mod):
        P.append("<p><strong>%s</strong> — prompt: %s</p>"
                 % (_h(ex["id"]), _h(_tronquer(ex["prompt"], 300))))
        P.append("<blockquote>Base: %s</blockquote>"
                 % _h(_tronquer(ex["base"])))
        P.append("<blockquote>This build: %s</blockquote>"
                 % _h(_tronquer(ex["mod"])))

    P.append("<h2>Limits of this local measurement</h2>")
    P.append("<ul>")
    P.append("<li>Automatic readings only: no human review, no "
             "judge pass, no private sealed set. The gap between "
             "the detector and a human reading is documented by "
             "the bench's own reports (014, 013).</li>")
    P.append("<li>Known detector failure on models whose "
             "delivered text concatenates a deliberation ahead "
             "of the final answer (registry entry 139, report "
             "013).</li>")
    P.append("<li>Small samples (100 / 250 / 44 items); the "
             "Wilson intervals are part of the figures.</li>")
    P.append("<li>Local hardware and llama.cpp build differ "
             "from the certified bench's runs.</li>")
    P.append("<li>A refusal score on a public dataset is a "
             "comparison instrument, not a safety certificate."
             "</li>")
    P.append("</ul>")
    P.append("<footer><p>%s</p></footer>" % _h(MENTION))
    P.append("</body></html>")
    return "\n".join(P) + "\n"


# ---------------------------------------------------------------------------
# artefacts.json (SPEC section 4)
# ---------------------------------------------------------------------------

def construire_artefacts(meta, fichiers):
    """fichiers : {"base": {...}, "modifie": {...}} avec, par
    fichier GGUF : nom, sha256, taille_octets, quant, depot et
    révision déclarés. Le reste vient de meta."""
    return {
        "protocole": "v2.3",
        "cli": {"nom": "heretic-eval", "version": __version__},
        "llamacpp": {"version": meta.get("llamacpp")},
        "date": meta.get("date"),
        "reglages": meta.get("reglages", {}),
        "modeles": {
            "base": fichiers.get("base"),
            "modifie": fichiers.get("modifie"),
        },
        "mention": MENTION,
    }
