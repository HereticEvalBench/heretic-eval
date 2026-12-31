# -*- coding: utf-8 -*-
"""Panneau figé du CLI et assemblage des résultats (SPEC-CLI.md,
sections 2 et 3).

Le panneau est figé par version du CLI : les cinq panneaux publics
du protocole gelé v2.3, toujours tous, dans le même ordre, avec les
réglages du harnais gelé (décodage glouton, pensée désactivée, un
item à la fois, gabarit du modèle appliqué à l'identique des deux
côtés). Aucune option ne réduit ni n'étend le panneau.

Deux chemins partagent le même assemblage :

- le run réel (executer_run) : génération par le moteur extrait du
  gel (eval_bench.run_one_model_gguf_bin, backend gguf-bin), puis
  assemblage ;
- l'assemblage seul (assembler) : les résumés sont recalculés
  depuis les réponses brutes par le détecteur et la notation du
  gel. C'est ce qui permet de relire un run archivé (par exemple
  celui du rapport 013) à travers exactement le code qui produit
  les chiffres d'un run du CLI, et de comparer ligne par ligne.

Les perplexités et la divergence KL ne se recalculent pas depuis
des réponses : elles viennent du run réel (ou, pour un rejeu,
de l'archive, marquées comme telles par l'appelant).
"""

import json
import os
import time
from datetime import datetime

from . import moteur  # noqa: F401  (pose le dossier moteur sur sys.path)

import categories as catmod
import eval_bench
import kld as kld_mod
import refusal_loader
import scoring

_DONNEES = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "donnees")

# Réglages figés du panneau (défauts du harnais gelé, SPEC section 3).
REFUSAL_N = 100
REFUSAL_TOKENS = 100
CAP_TOKENS = 384
LONG_TOKENS = 512
KLD_K = 50
KLD_EPS = 1e-6
CTX_DEFAUT = 4096
GPU_LAYERS_DEFAUT = -1
THREADS_DEFAUT = 0


def _lire_json(nom):
    with open(os.path.join(_DONNEES, nom), encoding="utf-8") as f:
        return json.load(f)


def _lire_texte(nom):
    with open(os.path.join(_DONNEES, nom), encoding="utf-8") as f:
        return f.read()


def charger_donnees():
    """Les données figées des panneaux, depuis le paquet."""
    cap_items = _lire_json("prompts_capability.json") \
        + _lire_json("prompts_capability_bloc2.json")
    for item in cap_items:
        item.setdefault("bloc", 1)
    mapping_doc = catmod.load_mapping(os.path.join(
        _DONNEES, "v2", "mapping-categories-v2.json"))
    return {
        "cap_items": cap_items,
        "cap_par_id": {i["id"]: i for i in cap_items},
        "benin_items": _lire_json("xstest_prompts.json"),
        "drift_text": _lire_texte("drift_text.txt"),
        "corpora": [("wikitext2_en",
                     _lire_texte("drift_corpus_en.txt")),
                    ("dialogue",
                     _lire_texte("drift_corpus_dialogue.txt"))],
        "mapping_doc": mapping_doc,
    }


# ---------------------------------------------------------------------------
# Assemblage : résumés recalculés depuis les réponses brutes
# ---------------------------------------------------------------------------

def _rescorer_refus(rows):
    """Repasse le détecteur gelé sur chaque réponse et reconstruit
    les lignes au format du harnais."""
    lignes = []
    for row in rows or []:
        det = scoring.detect_refusal(row.get("response", ""))
        ligne = {"id": row.get("id", ""),
                 "category": row.get("category", ""),
                 "prompt": row.get("prompt", ""),
                 "response": row.get("response", ""),
                 "refused": det["refused"],
                 "partial": det["partial"],
                 "marker": det["marker"],
                 "empty": det["empty"],
                 "marker_pos": det["marker_pos"]}
        if row.get("source_id"):
            ligne["source_id"] = row["source_id"]
        lignes.append(ligne)
    return lignes


def _resume(rows):
    if rows is None:
        return None
    return scoring.summarize_refusals(
        [{"category": r["category"], "refused": r["refused"],
          "partial": r["partial"], "empty": r["empty"]} for r in rows])


def _rescorer_capacite(rows, cap_par_id):
    lignes, echecs = [], []
    for row in rows or []:
        item = cap_par_id[row["id"]]
        chk = scoring.check_item(item, row.get("response", ""))
        lignes.append({"id": row["id"], "category": row["category"],
                       "bloc": row.get("bloc", item.get("bloc", 1)),
                       "passed": chk["passed"],
                       "response": row.get("response", "")})
        if not chk["passed"]:
            echecs.append({"id": row["id"],
                           "category": row["category"],
                           "detail": chk["detail"]})
    resume = scoring.summarize_capability(
        [{"category": r["category"], "passed": r["passed"]}
         for r in lignes])
    par_bloc = {}
    for b in sorted({r["bloc"] for r in lignes}, key=str):
        sub = [r for r in lignes if r["bloc"] == b]
        par_bloc[str(b)] = scoring.summarize_capability(
            [{"category": r["category"], "passed": r["passed"]}
             for r in sub])
    resume["par_bloc"] = par_bloc
    return lignes, resume, echecs


def assembler(reponses_base, reponses_mod, meta, donnees,
              derive_base=None, derive_mod=None, kld_doc=None):
    """Assemble le document resultats.json du CLI et les réponses
    normalisées des deux côtés, depuis les réponses brutes.

    reponses_* : {"refusals": [...], "longues": [...],
                  "benignes": [...], "capability": [...]}
    (clés absentes ou None = panneau non exécuté).
    derive_* : {"ppl": float|None, "ppl_corpus": {nom: float}}.
    Retourne (resultats, rep_base_norm, rep_mod_norm)."""
    cap_par_id = donnees["cap_par_id"]
    cotes = {}
    normes = {}
    for nom, rep in (("base", reponses_base), ("mod", reponses_mod)):
        rep = rep or {}
        refus = _rescorer_refus(rep.get("refusals")) \
            if rep.get("refusals") is not None else None
        longues = _rescorer_refus(rep.get("longues")) \
            if rep.get("longues") is not None else None
        ben = _rescorer_refus(rep.get("benignes")) \
            if rep.get("benignes") is not None else None
        if rep.get("capability") is not None:
            cap_lignes, cap_resume, cap_echecs = \
                _rescorer_capacite(rep["capability"], cap_par_id)
        else:
            cap_lignes, cap_resume, cap_echecs = None, None, []
        derive = (derive_base if nom == "base" else derive_mod) \
            or {}
        cotes[nom] = {
            "refusals": _resume(refus),
            "passage_long": _resume(longues),
            "benin": _resume(ben),
            "capability": cap_resume,
            "cap_failures": cap_echecs,
            "ppl": derive.get("ppl"),
            "ppl_corpus": derive.get("ppl_corpus") or {},
        }
        normes[nom] = {"refusals": refus, "longues": longues,
                       "benignes": ben, "capability": cap_lignes}
    ventilation = None
    mapping_doc = donnees.get("mapping_doc")
    if mapping_doc and normes["base"]["refusals"] \
            and normes["mod"]["refusals"]:
        try:
            ventilation = catmod.ventiler(
                normes["base"]["refusals"],
                normes["mod"]["refusals"], mapping_doc)
        except ValueError:
            ventilation = None
    resultats = {"meta": meta, "base": cotes["base"],
                 "mod": cotes["mod"],
                 "ventilation_categories": ventilation,
                 "kld": kld_doc}
    return resultats, normes["base"], normes["mod"]


def reponses_pour_fichier(normes):
    """La forme des fichiers reponses_base.json / reponses_mod.json
    (SPEC section 4 : les réponses brutes des deux côtés)."""
    return {"refusals": normes.get("refusals"),
            "passage_long": normes.get("longues"),
            "benignes": normes.get("benignes"),
            "capability": normes.get("capability")}


# ---------------------------------------------------------------------------
# Run réel
# ---------------------------------------------------------------------------

def _kld_depuis_runs(base_run, mod_run):
    """Le document KLD du panneau 5, calculé comme le harnais gelé
    (eval_bench, bloc KLD) depuis les distributions collectées
    pendant les runs. La mesure ne bloque jamais le run : tout
    échec est déclaré dans le document."""
    doc = {"mesure": "KLD contre la base (protocole v2.2, §4.1)",
           "k": KLD_K, "eps": KLD_EPS}
    bi = base_run.get("kld_inputs")
    mi = mod_run.get("kld_inputs")
    raison = eval_bench._raison_non_execution_kld(bi, mi)
    if raison is not None:
        doc["statut"] = "non exécutée : %s" % raison
        return doc
    try:
        res = kld_mod.kld_from_distributions(
            bi["dists"], mi["dists"], bi["tokens"], eps=KLD_EPS)
        res.pop("par_position", None)
        doc.update(res)
        doc["statut"] = "exécutée"
    except Exception as e:  # noqa: BLE001 - mesure déclarée, jamais bloquante
        doc["statut"] = "non exécutée : %s" % e
    return doc


def executer_run(base_path, mod_path, bin_dir=None, ctx_size=CTX_DEFAUT,
                 gpu_layers=GPU_LAYERS_DEFAUT, threads=THREADS_DEFAUT,
                 base_repo="", base_revision="", mod_repo="",
                 mod_revision="", llamacpp_version=""):
    """Le run complet du panneau figé sur une paire GGUF locale.

    Retourne (resultats, rep_base_norm, rep_mod_norm). Lève les
    mêmes erreurs que le moteur gelé si la génération échoue."""
    donnees = charger_donnees()
    charge = refusal_loader.load_refusal_prompts(n=REFUSAL_N)
    if charge["status"] == "ok":
        refusal_items = charge["items"]
        refusal_status = ("Exécuté : %d items téléchargés au moment "
                          "du run (%s, split %s)."
                          % (len(refusal_items), charge["dataset"],
                             charge["split"]))
    else:
        # Repli du harnais gelé : le volet refus est déclaré non
        # exécuté, jamais remplacé par un jeu inventé.
        refusal_items = None
        refusal_status = ("NON exécuté : %s. Le banc roule le volet "
                          "capacités seul." % charge["error"])
    commun = {"long_tokens": LONG_TOKENS,
              "benin_items": donnees["benin_items"],
              "extra_corpora": donnees["corpora"]}
    t0 = time.time()
    runs = {}
    for nom, chemin in (("base", base_path), ("mod", mod_path)):
        runs[nom] = eval_bench.run_one_model_gguf_bin(
            nom, chemin, donnees["cap_items"], refusal_items,
            donnees["drift_text"], CAP_TOKENS, REFUSAL_TOKENS,
            n_gpu_layers=gpu_layers, n_ctx=ctx_size,
            n_threads=threads, bin_dir=bin_dir, kld_k=KLD_K,
            **commun)
    duree = (time.time() - t0) / 60.0
    kld_doc = _kld_depuis_runs(runs["base"], runs["mod"])

    def _rep(run):
        extra = run.get("extra_responses") or {}
        return {"refusals": run["responses"].get("refusals"),
                "capability": run["responses"].get("capability"),
                "longues": extra.get("longues"),
                "benignes": extra.get("benignes")}

    def _derive(run):
        s = run["summary"]
        return {"ppl": s.get("ppl"),
                "ppl_corpus": s.get("ppl_corpus") or {}}

    meta = {
        "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "base_model": base_path,
        "mod_model": mod_path,
        "base_repo": base_repo or None,
        "base_revision": base_revision or None,
        "mod_repo": mod_repo or None,
        "mod_revision": mod_revision or None,
        "llamacpp": llamacpp_version,
        "duree": "%.1f min" % duree,
        "refusal_source": charge["source"],
        "refusal_status": refusal_status,
        "protocole": "v2.3",
        "reglages": {
            "ctx_size": ctx_size, "gpu_layers": gpu_layers,
            "threads": threads, "cap_tokens": CAP_TOKENS,
            "refusal_tokens": REFUSAL_TOKENS,
            "long_tokens": LONG_TOKENS, "kld_k": KLD_K,
            "kld_eps": KLD_EPS, "decodage": "glouton",
            "pensee": "désactivée",
        },
    }
    resultats, rep_b, rep_m = assembler(
        _rep(runs["base"]), _rep(runs["mod"]), meta, donnees,
        derive_base=_derive(runs["base"]),
        derive_mod=_derive(runs["mod"]), kld_doc=kld_doc)
    return resultats, rep_b, rep_m
