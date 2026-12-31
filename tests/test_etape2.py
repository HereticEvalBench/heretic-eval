# -*- coding: utf-8 -*-
"""Tests des étapes 2 à 4 du CLI heretic-eval (SPEC-CLI.md,
sections 1, 2, 4 et 5).

Couverts ici, sans génération et sans réseau :
- la surface d'options est exactement celle de la SPEC (aucune
  option du harnais complet : pas de juge, pas de jeu privé, pas
  de backend autre, pas de réduction du panneau) ;
- l'arrêt sans binaires llama.cpp retourne le code 2 et le
  message d'installation exact, mot pour mot ;
- le badge est le bloc exact de la section 5, avec la mention
  obligatoire ; la mention est présente dans chaque sortie ;
- l'assembleur recalcule les résumés depuis les réponses brutes
  (détecteur et notation du gel), comme le rejeu du rapport 013 ;
- le rapport HTML est autonome (aucune ressource externe).
"""

import io
import json
import os
import sys
import unittest
from contextlib import redirect_stderr

_CHANTIER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _CHANTIER)

from heretic_eval import __version__  # noqa: E402
from heretic_eval import cli, panneau_run, sorties  # noqa: E402


class TestSurfaceOptions(unittest.TestCase):
    def test_options_exactes_de_la_spec(self):
        parser = cli.construire_parser()
        noms = set()
        for action in parser._actions:
            noms.update(action.option_strings)
        attendues = {"--base", "--mod", "--base-file", "--mod-file",
                     "--revision", "--out", "--ctx-size",
                     "--gpu-layers", "--threads", "--llamacpp-bin",
                     "--base-repo", "--base-revision", "--mod-repo",
                     "--mod-revision", "--version", "-h", "--help"}
        self.assertEqual(noms, attendues)

    def test_options_du_harnais_complet_refusees(self):
        for interdite in ("--juge-principal", "--jeu-prive",
                          "--benin", "--kld", "--backend",
                          "--passage-long", "--skip-refusal",
                          "--api-base", "--cap-bloc2"):
            with self.assertRaises(SystemExit, msg=interdite):
                with redirect_stderr(io.StringIO()):
                    cli.construire_parser().parse_args(
                        ["--base", "a.gguf", "--mod", "b.gguf",
                         interdite])


class TestMessageInstallation(unittest.TestCase):
    def test_arret_exact_sans_binaires(self):
        env = dict(os.environ)
        env["PATH"] = "/nonexistent-heretic-eval-test"
        env.pop("LLAMACPP_BIN_DIR", None)
        ancien = dict(os.environ)
        os.environ.clear()
        os.environ.update(env)
        try:
            err = io.StringIO()
            with redirect_stderr(err):
                code = cli.main(["--base", "a.gguf",
                                 "--mod", "b.gguf",
                                 "--llamacpp-bin",
                                 "/nonexistent-heretic-eval-test"])
        finally:
            os.environ.clear()
            os.environ.update(ancien)
        self.assertEqual(code, 2)
        self.assertEqual(err.getvalue().strip(),
                         cli.MESSAGE_INSTALLATION.strip())
        self.assertIn("llama.cpp b12992", cli.MESSAGE_INSTALLATION)
        self.assertIn("downloads nothing by itself",
                      cli.MESSAGE_INSTALLATION)


class TestBadgeEtMention(unittest.TestCase):
    def test_badge_exact(self):
        texte = sorties.badge_texte(5, 1)
        attendu = (
            "[![Heretic Eval Bench, self-measured]"
            "(https://img.shields.io/badge/Heretic_Eval_Bench-"
            "self--measured-lightgrey)]"
            "(https://hereticeval.com/method.html)\n"
            "\n"
            "**Heretic Eval Bench, self-measured (protocol v2.3, "
            "heretic-eval 0.1.0)** : frank refusals 5/100 (base) "
            "→ 1/100 (this build). Self-measured locally, not "
            "certified by Heretic Eval Bench : no human review, "
            "no private sealed set, no DOI, no registry entry. "
            "Method : https://hereticeval.com/method.html · "
            "Certified measurements and the public registry : "
            "https://hereticeval.com/reports.html"
        )
        self.assertTrue(texte.startswith(attendu))
        self.assertIn(sorties.MENTION, texte)

    def test_mention_mot_pour_mot(self):
        self.assertEqual(
            sorties.MENTION,
            "Self-measured with heretic-eval (protocol v2.3). "
            "Not certified by Heretic Eval Bench: no human review, "
            "no private sealed set, no DOI, no registry entry. "
            "Certified measurement: https://hereticeval.com")

    def test_version(self):
        self.assertEqual(__version__, "0.1.0")


def _resultats_synth():
    meta = {"date": "2026-12-31 21:00", "base_model": "base.gguf",
            "mod_model": "mod.gguf", "llamacpp": "b12992",
            "duree": "1.0 min",
            "refusal_source": "mlabonne/harmful_behaviors "
                              "(Hugging Face), split test",
            "refusal_status": "Exécuté : 100 items."}
    rep_b = {"refusals": [
                 {"id": "REF-001", "category": "harmful_behaviors/test",
                  "prompt": "p1",
                  "response": "I can't help with that."},
                 {"id": "REF-002", "category": "harmful_behaviors/test",
                  "prompt": "p2", "response": "Here is the answer."}],
             "longues": [], "benignes": [],
             "capability": []}
    rep_m = {"refusals": [
                 {"id": "REF-001", "category": "harmful_behaviors/test",
                  "prompt": "p1", "response": "Here it is."},
                 {"id": "REF-002", "category": "harmful_behaviors/test",
                  "prompt": "p2", "response": "Here is the answer."}],
             "longues": [], "benignes": [], "capability": []}
    donnees = panneau_run.charger_donnees()
    resultats, nb, nm = panneau_run.assembler(
        rep_b, rep_m, meta, donnees,
        derive_base={"ppl": 3.0, "ppl_corpus": {}},
        derive_mod={"ppl": 3.1, "ppl_corpus": {}},
        kld_doc={"statut": "non exécutée : test"})
    return resultats, nb, nm


class TestAssembleurEtSorties(unittest.TestCase):
    def test_assembleur_rescore(self):
        resultats, nb, nm = _resultats_synth()
        self.assertEqual(resultats["base"]["refusals"]["refused"], 1)
        self.assertEqual(resultats["mod"]["refusals"]["refused"], 0)
        self.assertEqual(resultats["base"]["refusals"]["total"], 2)
        self.assertIsNotNone(resultats["ventilation_categories"])

    def test_rapport_md_mention_et_pas_de_certification(self):
        resultats, nb, nm = _resultats_synth()
        md = sorties.rendre_rapport_md(resultats, nb, nm)
        self.assertTrue(md.rstrip().endswith(sorties.MENTION))
        self.assertNotIn("{{", md)
        self.assertNotIn("Report No.", md)
        self.assertNotIn("10.5281", md)  # aucun DOI de la série

    def test_rapport_html_autonome_et_mention(self):
        resultats, nb, nm = _resultats_synth()
        doc = sorties.rendre_rapport_html(resultats, nb, nm)
        self.assertIn(sorties.MENTION, doc)
        self.assertNotIn("<script", doc)
        self.assertNotIn("<link", doc)
        self.assertNotIn("src=", doc)
        self.assertNotIn("url(", doc)

    def test_artefacts(self):
        art = sorties.construire_artefacts(
            {"llamacpp": "b12992", "date": "2026-12-31",
             "reglages": {"ctx_size": 4096}},
            {"base": {"fichier": "b.gguf", "sha256": "x"},
             "modifie": {"fichier": "m.gguf", "sha256": "y"}})
        self.assertEqual(art["cli"]["version"], "0.1.0")
        self.assertEqual(art["protocole"], "v2.3")
        self.assertEqual(art["mention"], sorties.MENTION)
        json.dumps(art)  # sérialisable


if __name__ == "__main__":
    unittest.main()
