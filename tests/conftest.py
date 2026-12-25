"""Préparation des tests : entraîne les modèles dans un répertoire temporaire
et configure l'API pour ne dépendre ni de PostgreSQL ni de Redis."""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

MODEL_DIR = "/tmp/models_pytest"
os.environ.update(
    {
        "MODEL_DIR": MODEL_DIR,
        "MODEL_VERSION": "v1",
        "DB_HOST": "127.0.0.1",
        "CACHE_HOST": "127.0.0.1",
    }
)

if not os.path.exists(os.path.join(MODEL_DIR, "model_v1.pkl")):
    from train import main as train_main

    train_main(
        [
            "--data",
            os.path.join(ROOT, "data", "raw", "german.data"),
            "--out",
            MODEL_DIR,
        ]
    )
