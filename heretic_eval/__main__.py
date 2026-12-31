# -*- coding: utf-8 -*-
"""Point d'entrée `python3 -m heretic_eval` : la même commande que
`heretic-eval`."""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
