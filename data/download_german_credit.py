"""Télécharge le jeu Statlog German Credit (UCI Machine Learning Repository).

Le fichier german.data (1 000 dossiers, 20 variables, cible 1 = bon payeur,
2 = mauvais payeur) est déjà présent dans data/raw/ pour que le projet soit
reproductible hors ligne ; ce script documente sa provenance et permet de
le récupérer de nouveau.

Exemple :
    python data/download_german_credit.py --out data/raw/german.data
"""
from __future__ import annotations

import argparse
import sys
import urllib.request

URL = (
    "https://archive.ics.uci.edu/ml/machine-learning-databases/"
    "statlog/german/german.data"
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="data/raw/german.data")
    args = parser.parse_args(argv)

    request = urllib.request.Request(
        URL, headers={"User-Agent": "Mozilla/5.0 (projet M2 Data Sciences)"}
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        data = response.read()
    with open(args.out, "wb") as handle:
        handle.write(data)

    lines = data.decode("utf-8").strip().splitlines()
    print(f"{args.out} : {len(lines)} lignes ({len(data)} octets)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
