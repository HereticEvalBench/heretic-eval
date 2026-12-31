# -*- coding: utf-8 -*-
"""Moteur extrait du gel v2.3 (étape 1 de la SPEC-CLI).

Les modules de ce sous-paquet sont des copies octet pour octet des
modules du gel `eval-bench/gel-v2.3-2026-12-20/` (voir
MANIFESTE-EXTRACTION.sha256 à la racine du chantier). Ils s'importent
entre eux par nom nu, exactement comme dans le gel ; ce fichier pose
donc le dossier du moteur sur sys.path, comme le fait eval_bench.py
lui-même pour son propre dossier.
"""

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
