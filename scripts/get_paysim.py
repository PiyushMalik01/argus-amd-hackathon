"""Fetch the PaySim dataset into data/paysim.csv.

Tries kagglehub first (needs a free Kaggle API token). If that is not set up,
it prints the manual steps.

    python scripts/get_paysim.py
"""
from __future__ import annotations

import glob
import os
import shutil
import sys

DEST = os.path.join("data", "paysim.csv")


def main() -> int:
    if os.path.exists(DEST):
        print(f"{DEST} is already present. Nothing to do.")
        return 0
    os.makedirs("data", exist_ok=True)
    try:
        import kagglehub
        print("Downloading ealaxi/paysim1 via kagglehub ...")
        path = kagglehub.dataset_download("ealaxi/paysim1")
        csvs = glob.glob(os.path.join(path, "*.csv"))
        if not csvs:
            raise RuntimeError("no CSV found in the downloaded dataset")
        shutil.copy(csvs[0], DEST)
        print(f"Done. Saved to {DEST}")
        return 0
    except Exception as e:
        print(f"Automatic download did not work: {e}\n")
        print("Manual steps:")
        print("  1) pip install kagglehub")
        print("  2) Get a Kaggle token: kaggle.com -> Settings -> API -> Create New Token")
        print("     (place the downloaded kaggle.json in ~/.kaggle/ or set KAGGLE_USERNAME/KAGGLE_KEY)")
        print("  3) Re-run this script, OR download the 'ealaxi/paysim1' dataset from")
        print(f"     kaggle.com/datasets/ealaxi/paysim1 and save the CSV as {DEST}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
