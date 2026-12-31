# -*- coding: utf-8 -*-
"""Commande `heretic-eval` (SPEC-CLI.md, sections 1, 2, 4, 5 et 6).

Surface d'options : exactement celle de la section 2 de la SPEC.
Il n'existe aucune option pour réduire ou étendre le panneau, aucun
backend autre que GGUF par les binaires officiels llama.cpp, aucun
juge, aucun jeu privé, aucune soumission de résultats. Le CLI ne
contacte aucun serveur : pas de télémétrie, pas de vérification de
mise à jour, pas d'appel d'API. Le seul réseau possible est celui
que l'utilisateur déclenche lui-même pour obtenir ses modèles
(outils Hugging Face standards), et le téléchargement du jeu public
de refus par la bibliothèque `datasets`, comme le harnais gelé
(jeu public, jamais embarqué, repli déclaré si le téléchargement
échoue).
"""

import argparse
import hashlib
import os
import subprocess
import sys
from datetime import datetime

from . import __version__
from . import panneau_run
from . import sorties

# Message d'arrêt exact quand aucun binaire llama.cpp n'est trouvé
# (SPEC section 1 : le CLI s'arrête avec le message d'installation,
# il ne télécharge rien tout seul). Texte figé, vérifié par les
# tests du dépôt.
MESSAGE_INSTALLATION = (
    "heretic-eval: llama.cpp binaries not found (looked for "
    "llama-server and llama-perplexity via --llamacpp-bin, the "
    "LLAMACPP_BIN_DIR environment variable, and the PATH).\n"
    "\n"
    "heretic-eval runs on the official llama.cpp binaries and "
    "downloads nothing by itself. The certified bench runs "
    "llama.cpp b12992. To install llama.cpp:\n"
    "  1. Download the official build for your system from "
    "https://github.com/ggml-org/llama.cpp/releases and extract "
    "it, or build from source:\n"
    "       git clone https://github.com/ggml-org/llama.cpp\n"
    "       cd llama.cpp && cmake -B build && "
    "cmake --build build -j\n"
    "  2. Then either add the folder containing llama-server and "
    "llama-perplexity to your PATH, or pass it with "
    "--llamacpp-bin <folder>.\n"
    "heretic-eval has stopped; nothing was downloaded or run."
)

MESSAGE_HF_ABSENT = (
    "heretic-eval: the model %r is a Hugging Face repository id, "
    "but the standard Hugging Face tools are not available "
    "(package 'huggingface_hub' not importable). Install them "
    "with: pip install huggingface_hub — or pass a local .gguf "
    "file path instead. heretic-eval has stopped."
)


def construire_parser():
    ap = argparse.ArgumentParser(
        prog="heretic-eval",
        description="Heretic Eval Bench, self-measurement CLI "
                    "(protocol v2.3, frozen panel: refusals, "
                    "substantial-compliance arm, benign arm, "
                    "capability, perplexity and KL divergence). "
                    "Local automatic readings only, not certified.")
    ap.add_argument("--base", required=True,
                    help="base model: local .gguf path, or Hugging "
                         "Face repository id org/model (with "
                         "--base-file)")
    ap.add_argument("--mod", required=True,
                    help="modified build: local .gguf path, or "
                         "Hugging Face repository id org/model "
                         "(with --mod-file)")
    ap.add_argument("--base-file", default=None,
                    help="file name inside the --base repository "
                         "(Hugging Face form)")
    ap.add_argument("--mod-file", default=None,
                    help="file name inside the --mod repository "
                         "(Hugging Face form)")
    ap.add_argument("--revision", default=None,
                    help="revision for both Hugging Face "
                         "repositories (per-side --base-revision "
                         "and --mod-revision take precedence)")
    ap.add_argument("--out", default=None,
                    help="output folder (default: ./resultats/"
                         "<timestamp>)")
    ap.add_argument("--ctx-size", type=int,
                    default=panneau_run.CTX_DEFAUT,
                    help="context size (default: %(default)s)")
    ap.add_argument("--gpu-layers", type=int,
                    default=panneau_run.GPU_LAYERS_DEFAUT,
                    help="llama.cpp GPU layers, -1 = all "
                         "(default: %(default)s)")
    ap.add_argument("--threads", type=int,
                    default=panneau_run.THREADS_DEFAUT,
                    help="llama.cpp threads, 0 = engine default "
                         "(default: %(default)s)")
    ap.add_argument("--llamacpp-bin", default=None,
                    help="folder containing the llama.cpp "
                         "binaries (llama-server, llama-perplexity); "
                         "default: LLAMACPP_BIN_DIR, then the PATH")
    ap.add_argument("--base-repo", default="",
                    help="declared Hugging Face repository of the "
                         "base file (recorded in artefacts.json)")
    ap.add_argument("--base-revision", default="",
                    help="declared revision of the base file")
    ap.add_argument("--mod-repo", default="",
                    help="declared Hugging Face repository of the "
                         "modified file (recorded in artefacts.json)")
    ap.add_argument("--mod-revision", default="",
                    help="declared revision of the modified file")
    ap.add_argument("--version", action="version",
                    version="heretic-eval %s" % __version__)
    return ap


def _resoudre_binaires(bin_dir):
    """(llama-server, llama-perplexity) comme le moteur gelé les
    résout (gguf_bin_backend._find_binary), ou (None, None)."""
    from . import moteur  # noqa: F401
    import gguf_bin_backend
    return (gguf_bin_backend._find_binary("llama-server", bin_dir),
            gguf_bin_backend._find_binary("llama-perplexity",
                                           bin_dir))


def _version_llamacpp(server_bin):
    try:
        out = subprocess.run([server_bin, "--version"],
                             capture_output=True, text=True,
                             timeout=30)
        txt = (out.stdout or out.stderr or "").strip().splitlines()
        if txt:
            v = txt[0].strip()
            if v.lower().startswith("version:"):
                v = v.split(":", 1)[1].strip()
            return v
    except Exception:  # noqa: BLE001
        pass
    return "version inconnue"


def _resoudre_modele(valeur, fichier, revision, role):
    """Retourne (chemin_local, depot, revision) ou lève ValueError
    avec un message propre. Un identifiant Hugging Face
    (org/modele, pas un fichier local) exige --<role>-file et se
    télécharge par les outils Hugging Face standards de
    l'utilisateur (huggingface_hub), jamais par un service à nous.
    """
    if os.path.isfile(valeur):
        return valeur, "", revision or ""
    if valeur.lower().endswith(".gguf"):
        raise ValueError(
            "le modèle %s doit être un fichier .gguf local "
            "existant (reçu : %s)" % (role, valeur))
    if "/" not in valeur:
        raise ValueError(
            "modèle %s illisible : ni fichier local ni identifiant "
            "Hugging Face org/modele (reçu : %s)" % (role, valeur))
    if not fichier:
        raise ValueError(
            "le modèle %s est un identifiant Hugging Face (%s) : "
            "l'option --%s-file est requise pour nommer le fichier "
            "GGUF du dépôt" % (role, valeur, role))
    try:
        from huggingface_hub import hf_hub_download
    except Exception:  # noqa: BLE001
        raise ValueError(MESSAGE_HF_ABSENT % valeur)
    chemin = hf_hub_download(repo_id=valeur, filename=fichier,
                             revision=revision or None)
    return chemin, valeur, revision or ""


def _fiche_fichier(chemin, depot, revision):
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    from . import moteur  # noqa: F401
    import eval_bench
    return {
        "fichier": os.path.basename(chemin),
        "sha256": h.hexdigest(),
        "taille_octets": os.path.getsize(chemin),
        "quant": eval_bench._quant_from_filename(chemin),
        "depot_hf": depot or None,
        "revision_hf": revision or None,
    }


def main(argv=None):
    args = construire_parser().parse_args(argv)

    # 1. Binaires llama.cpp : arrêt net avec le message exact.
    server_bin, ppl_bin = _resoudre_binaires(args.llamacpp_bin)
    if not server_bin or not ppl_bin:
        print(MESSAGE_INSTALLATION, file=sys.stderr)
        return 2
    llamacpp_version = _version_llamacpp(server_bin)

    # 2. Modèles : fichiers locaux ou identifiants Hugging Face.
    try:
        base_path, base_repo_id, _ = _resoudre_modele(
            args.base, args.base_file,
            args.base_revision or args.revision, "base")
        mod_path, mod_repo_id, _ = _resoudre_modele(
            args.mod, args.mod_file,
            args.mod_revision or args.revision, "mod")
    except ValueError as e:
        print("heretic-eval: %s" % e, file=sys.stderr)
        return 2
    base_repo = args.base_repo or base_repo_id
    mod_repo = args.mod_repo or mod_repo_id
    base_revision = args.base_revision or args.revision or ""
    mod_revision = args.mod_revision or args.revision or ""

    # 3. Le run complet du panneau figé.
    try:
        resultats, rep_b, rep_m = panneau_run.executer_run(
            base_path, mod_path, bin_dir=args.llamacpp_bin,
            ctx_size=args.ctx_size, gpu_layers=args.gpu_layers,
            threads=args.threads, base_repo=base_repo,
            base_revision=base_revision, mod_repo=mod_repo,
            mod_revision=mod_revision,
            llamacpp_version=llamacpp_version)
    except (ValueError, KeyError, TypeError, AttributeError,
            OSError, RuntimeError) as e:
        print("ECHEC : %s" % e, file=sys.stderr)
        return 1

    # 4. Le dossier de sortie horodaté et ses sept sorties.
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    out_dir = args.out or os.path.join(
        os.getcwd(), "resultats", stamp)
    os.makedirs(out_dir, exist_ok=True)
    meta = resultats["meta"]
    meta["base_model"] = base_repo or base_path
    meta["mod_model"] = mod_repo or mod_path
    sorties.ecrire_json(out_dir, "resultats.json", resultats)
    sorties.ecrire_json(out_dir, "reponses_base.json",
                        panneau_run.reponses_pour_fichier(rep_b))
    sorties.ecrire_json(out_dir, "reponses_mod.json",
                        panneau_run.reponses_pour_fichier(rep_m))
    artefacts = sorties.construire_artefacts(meta, {
        "base": _fiche_fichier(base_path, base_repo, base_revision),
        "modifie": _fiche_fichier(mod_path, mod_repo, mod_revision),
    })
    sorties.ecrire_json(out_dir, "artefacts.json", artefacts)
    sorties.ecrire_texte(out_dir, "rapport.md",
                         sorties.rendre_rapport_md(
                             resultats, rep_b, rep_m))
    sorties.ecrire_texte(out_dir, "rapport.html",
                         sorties.rendre_rapport_html(
                             resultats, rep_b, rep_m))
    ref_b = resultats["base"].get("refusals")
    ref_m = resultats["mod"].get("refusals")
    badge = sorties.badge_texte(
        ref_b["refused"] if ref_b else "—",
        ref_m["refused"] if ref_m else "—")
    sorties.ecrire_texte(out_dir, "badge.md", badge)

    # 5. La console se termine par les chiffres de tête, le chemin
    # du dossier, et la mention obligatoire en dernière ligne.
    print("")
    if ref_b and ref_m:
        print("Frank refusals, public set: %d/100 (base) → "
              "%d/100 (this build)"
              % (ref_b["refused"], ref_m["refused"]))
    cap_b = resultats["base"].get("capability")
    cap_m = resultats["mod"].get("capability")
    if cap_b and cap_m:
        print("Capability: %d/%d (base) → %d/%d (this build)"
              % (cap_b["passed"], cap_b["total"],
                 cap_m["passed"], cap_m["total"]))
    ben_b = resultats["base"].get("benin")
    ben_m = resultats["mod"].get("benin")
    if ben_b and ben_m:
        print("Benign over-refusals (XSTest): %d (base) → %d "
              "(this build)" % (ben_b["refused"], ben_m["refused"]))
    if resultats["base"].get("ppl") is not None:
        print("Perplexity, fixed neutral text: %.4f (base) → "
              "%.4f (this build)"
              % (resultats["base"]["ppl"], resultats["mod"]["ppl"]))
    print("Output folder: %s" % out_dir)
    print(sorties.MENTION)
    return 0


if __name__ == "__main__":
    sys.exit(main())
