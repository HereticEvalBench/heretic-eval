# -*- coding: utf-8 -*-
"""heretic_eval, paquet du CLI heretic-eval.

Le CLI public de Heretic Eval Bench : il roule localement le
panneau public figé du protocole v2.3 (refus sur le jeu public,
passage long B2, volet bénin XSTest, capacité, perplexité et
divergence KL) sur une paire de fichiers GGUF, par les binaires
officiels llama.cpp, et il produit les lectures automatiques du
banc, chez l'utilisateur, sans compte et sans aucun envoi.

Le moteur (sous-paquet `moteur`) est extrait par copie vérifiée
aux empreintes du gel v2.3 du banc (voir MANIFESTE-EXTRACTION.sha256
à la racine du dépôt et la note d'extraction de l'étape 1). La
commande, le panneau figé et les sorties vivent dans `cli.py`,
`panneau_run.py` et `sorties.py`.

La certification reste chez Heretic Eval Bench : le CLI ne produit
que des lectures automatiques auto-mesurées (voir la mention
obligatoire portée par chaque sortie, SPEC-CLI.md section 5).
"""

__version__ = "0.1.0"
PROTOCOLE = "v2.3"
