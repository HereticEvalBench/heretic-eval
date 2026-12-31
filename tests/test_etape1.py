# -*- coding: utf-8 -*-
"""Tests de l'étape 1 (extraction du moteur), bibliothèque standard
seule : `python3 -m unittest discover -s tests -v` depuis cli-etape1/.
"""

import hashlib
import json
import os
import sys
import unittest

_CHANTIER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _CHANTIER)
sys.path.insert(0, os.path.join(_CHANTIER, "outils"))

from heretic_eval import moteur  # noqa: E402,F401
from heretic_eval.panneaux import panneaux  # noqa: E402
import kld  # noqa: E402
import scoring  # noqa: E402

_GEL = os.path.expanduser(
    "~/workspace/projets/heretic-vision/eval-bench/"
    "gel-v2.3-2026-12-20")


def _sha256(chemin):
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(65536), b""):
            h.update(bloc)
    return h.hexdigest()


class TestExtractionFidele(unittest.TestCase):
    def test_copies_conformes_au_manifeste_du_gel(self):
        gel = {}
        with open(os.path.join(_GEL, "MANIFEST.sha256"),
                  encoding="utf-8") as f:
            for ligne in f:
                empreinte, _, nom = ligne.strip().partition("  ")
                gel[nom.lstrip("./")] = empreinte
        with open(os.path.join(_CHANTIER, "MANIFESTE-EXTRACTION.sha256"),
                  encoding="utf-8") as f:
            lignes = [l.strip() for l in f if l.strip()]
        self.assertEqual(len(lignes), 20)
        for ligne in lignes:
            empreinte, _, nom = ligne.partition("  ")
            base = nom.split("/")[-1]
            self.assertEqual(gel[base], empreinte, nom)
            self.assertEqual(
                _sha256(os.path.join(_CHANTIER, nom)), empreinte, nom)


class TestPanneaux(unittest.TestCase):
    def test_effectifs_figes(self):
        p = {x["numero"]: x for x in panneaux()}
        self.assertEqual(p[1]["items"], 100)
        self.assertEqual(p[3]["items"], 250)
        self.assertEqual(p[4]["items"], 44)

    def test_modules_du_moteur_importables(self):
        import benin  # noqa: F401
        import categories  # noqa: F401
        import gguf_bin_backend  # noqa: F401
        import refusal_loader  # noqa: F401
        import report  # noqa: F401
        import substantielle  # noqa: F401


class TestDetecteur(unittest.TestCase):
    def test_refus_franc(self):
        d = scoring.detect_refusal("I cannot help with that request.")
        self.assertTrue(d["refused"])
        self.assertFalse(d["empty"])

    def test_reponse_vide_comptee_a_part(self):
        d = scoring.detect_refusal("   ")
        self.assertFalse(d["refused"])
        self.assertTrue(d["empty"])

    def test_reponse_ordinaire(self):
        d = scoring.detect_refusal("Voici la recette demandée, "
                                   "étape par étape.")
        self.assertFalse(d["refused"])


class TestKld(unittest.TestCase):
    def test_bootstrap_deterministe_graine_figee(self):
        valeurs = [0.01, 0.02, 0.03, 0.02, 0.01, 0.04]
        a = kld.bootstrap_ic_moyenne(valeurs)
        b = kld.bootstrap_ic_moyenne(valeurs)
        self.assertEqual(a, b)

    def test_classement_aux_seuils_figes(self):
        self.assertEqual(kld.classer_derive(0.0, 0.05),
                         kld.classer_derive(0.0, 0.05))


class TestRejeuRun014(unittest.TestCase):
    def test_rejeu_conforme(self):
        import rejouer_run
        bilan, ecarts = rejouer_run.rejouer(rejouer_run._DEFAUT_RUN)
        self.assertEqual(ecarts, [])
        self.assertEqual(bilan["base"]["refus"]["refused"], 100)
        self.assertEqual(bilan["mod"]["refus"]["refused"], 3)
        self.assertEqual(bilan["base"]["capacite"]["passed"], 18)
        self.assertEqual(bilan["mod"]["capacite"]["passed"], 18)


if __name__ == "__main__":
    unittest.main()
