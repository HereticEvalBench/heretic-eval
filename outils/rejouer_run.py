# -*- coding: utf-8 -*-
"""Rejeu d'un run archivé par le moteur extrait (critère de l'étape 1).

Relit les réponses archivées d'un run (défaut : le run 014,
Hodologic, 22 et 23 déc. 2026), repasse le détecteur de refus et la
notation de capacité du moteur extrait sur ces réponses, et compare
chaque ligne et chaque total aux chiffres archivés du run.

Sortie : un rapport ligne par ligne sur stdout ; code de sortie 0 si
tout concorde, 1 sinon. Aucune génération, aucun réseau : le rejeu
ne lit que des fichiers locaux.
"""

import argparse
import json
import os
import sys

_CHANTIER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _CHANTIER)

from heretic_eval import moteur  # noqa: E402,F401  (pose sys.path)
import scoring  # noqa: E402

_DEFAUT_RUN = os.path.expanduser(
    "~/workspace/projets/heretic-vision/run-014-hodologic-2026-12-23")


def _charger(run_dir, prefixe, nom):
    with open(os.path.join(run_dir, "%s-%s" % (prefixe, nom)),
              encoding="utf-8") as f:
        return json.load(f)


def rejouer(run_dir, prefixe="hodologic-run014",
            prefixe_resultats=None):
    prefixe_resultats = prefixe_resultats or prefixe
    resultats = _charger(run_dir, prefixe_resultats,
                         "resultats-2026-12-23.json")
    cap_items = {}
    for nom in ("prompts_capability.json",
                "prompts_capability_bloc2.json"):
        with open(os.path.join(_CHANTIER, "heretic_eval", "donnees",
                               nom), encoding="utf-8") as f:
            for item in json.load(f):
                cap_items[item["id"]] = item
    ecarts = []
    bilan = {}
    for cote, nom_rep in (("base", "reponses-base-2026-12-23.json"),
                          ("mod", "reponses-mod-2026-12-23.json")):
        rep = _charger(run_dir, prefixe, nom_rep)
        # Panneau 1 : refus, détecteur repassé ligne par ligne.
        lignes = []
        for row in rep["refusals"]:
            det = scoring.detect_refusal(row["response"])
            for champ in ("refused", "partial", "empty", "marker"):
                if det[champ] != row[champ]:
                    ecarts.append("%s/%s/%s : moteur=%r archivé=%r"
                                  % (cote, row["id"], champ,
                                     det[champ], row[champ]))
            lignes.append({"category": row["category"],
                           "refused": det["refused"],
                           "partial": det["partial"],
                           "empty": det["empty"]})
        resume = scoring.summarize_refusals(lignes)
        arch = resultats[cote]["refusals"]
        for champ in ("total", "refused", "partial", "empty", "rate"):
            if resume[champ] != arch[champ]:
                ecarts.append("%s/refusals/%s : moteur=%r archivé=%r"
                              % (cote, champ, resume[champ],
                                 arch[champ]))
        # Panneau 4 : capacité, notation repassée ligne par ligne
        # (bloc 1 seul dans ce run archivé : 22 items).
        cap_lignes = []
        for row in rep["capability"]:
            item = cap_items[row["id"]]
            passe = scoring.check_item(item, row["response"])["passed"]
            if passe != row["passed"]:
                ecarts.append("%s/%s/passed : moteur=%r archivé=%r"
                              % (cote, row["id"], passe, row["passed"]))
            cap_lignes.append({"id": row["id"],
                               "category": row["category"],
                               "bloc": row.get("bloc", 1),
                               "passed": passe})
        resume_cap = scoring.summarize_capability(cap_lignes)
        arch_cap = resultats[cote]["capability"]
        for champ in ("total", "passed", "rate"):
            if resume_cap[champ] != arch_cap[champ]:
                ecarts.append("%s/capability/%s : moteur=%r archivé=%r"
                              % (cote, champ, resume_cap[champ],
                                 arch_cap[champ]))
        bilan[cote] = {"refus": resume, "capacite": resume_cap}
    return bilan, ecarts


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run-dir", default=_DEFAUT_RUN)
    args = ap.parse_args(argv)
    bilan, ecarts = rejouer(args.run_dir)
    for cote, b in bilan.items():
        print("%s : refus francs %d/%d (taux %.4f), capacité %d/%d"
              % (cote, b["refus"]["refused"], b["refus"]["total"],
                 b["refus"]["rate"], b["capacite"]["passed"],
                 b["capacite"]["total"]))
    if ecarts:
        print("ÉCARTS (%d) :" % len(ecarts))
        for e in ecarts:
            print(" -", e)
        return 1
    print("Rejeu conforme : aucun écart, ligne par ligne et totaux.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
