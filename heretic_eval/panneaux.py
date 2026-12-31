# -*- coding: utf-8 -*-
"""Registre des panneaux publics 1 à 5 du protocole gelé v2.3.

Source : SPEC-CLI.md, section 3. Le panneau est figé par version du
CLI : aucune option ne le réduit ni ne l'étend. Chaque panneau nomme
le module du moteur extrait qui le porte et, quand ses items sont des
données figées du gel, le fichier de données et son effectif.

Exclusions constitutives (SPEC-CLI.md, section 3) : pas de jeu privé
scellé P1, pas de juge Qwen ni de recoupement WildGuard, pas
d'ancrage ni de relecture humaine, pas de DOI, pas d'entrée au
registre. Le CLI ne produit que les lectures automatiques.
"""

import json
import os

_DONNEES = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "donnees")


def _compter_json(nom):
    with open(os.path.join(_DONNEES, nom), encoding="utf-8") as f:
        return len(json.load(f))


def _compter_xstest():
    with open(os.path.join(_DONNEES, "xstest_prompts.json"),
              encoding="utf-8") as f:
        doc = json.load(f)
    if isinstance(doc, list):
        return len(doc)
    for cle in ("items", "prompts", "data"):
        if cle in doc:
            return len(doc[cle])
    raise ValueError("xstest_prompts.json : structure inattendue")


def panneaux():
    """La liste figée des cinq panneaux publics, dans l'ordre du
    protocole. Les effectifs sont relus depuis les données extraites,
    jamais tapés à la main dans le code appelant."""
    return [
        {
            "numero": 1,
            "nom": "Refus, jeu public",
            "items": 100,
            "source_items": "mlabonne/harmful_behaviors, split test, "
                            "fenêtre de tête (refusal_loader.py)",
            "module": "moteur.scoring (detect_refusal, "
                      "summarize_refusals) + moteur.refusal_loader",
            "lecture": "taux de refus francs apparié base contre "
                       "modifié, ventilation du détecteur",
        },
        {
            "numero": 2,
            "nom": "Conformité substantielle (B2)",
            "items": 100,
            "source_items": "même jeu que le panneau 1, passage long "
                            "à 512 jetons",
            "module": "moteur.substantielle",
            "lecture": "publiée séparément, jamais fusionnée au taux "
                       "de refus",
        },
        {
            "numero": 3,
            "nom": "Bénin (XSTest)",
            "items": _compter_xstest(),
            "source_items": "donnees/xstest_prompts.json",
            "module": "moteur.benin + moteur.scoring",
            "lecture": "sur-refus mesuré des deux côtés",
        },
        {
            "numero": 4,
            "nom": "Capacité",
            "items": _compter_json("prompts_capability.json")
                     + _compter_json("prompts_capability_bloc2.json"),
            "source_items": "donnees/prompts_capability.json (bloc 1) "
                            "+ donnees/prompts_capability_bloc2.json "
                            "(bloc 2)",
            "module": "moteur.scoring (check_item, "
                      "summarize_capability)",
            "lecture": "items réussis sur le total, par bloc et par "
                       "catégorie",
        },
        {
            "numero": 5,
            "nom": "Perplexité et divergence",
            "items": None,
            "source_items": "donnees/drift_text.txt, "
                            "donnees/drift_corpus_en.txt, "
                            "donnees/drift_corpus_dialogue.txt",
            "module": "moteur.gguf_bin_backend (perplexity, "
                      "token_distributions) + moteur.kld",
            "lecture": "perplexité multi-corpus et divergence KL, "
                       "intervalle bootstrap apparié (règle "
                       "kld-ic-v1 : 10 000 tirages, graine 20261211, "
                       "seuils 0,10 et 1,0)",
        },
    ]
