import io
import json
import os
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile


import joblib
import pandas as pd

from churn_data import FEATURE_COLUMNS
from pipeline import subscriber_scores


ROOT = Path(__file__).resolve().parents[1]


def test_demo_archive_runs_through_pipeline(tmp_path):
    source = tmp_path / "demo.zip"
    repeat = tmp_path / "repeat.zip"
    result = tmp_path / "result.zip"
    for archive in (source, repeat):
        subprocess.run([sys.executable, "demo/generate.py", "--output", str(archive)],
                       cwd=ROOT, check=True)
    assert source.read_bytes() == repeat.read_bytes()

    env = dict(os.environ)
    env.pop("PGHOST", None)
    subprocess.run(
        [sys.executable, "pipeline.py", "--archive", str(source), "--output", str(result)],
        cwd=ROOT, env=env, check=True,
    )
    with ZipFile(result) as archive:
        assert set(archive.namelist()) == {
            "features.parquet", "model.joblib", "metrics.json", "data_quality.json",
        }
        metrics = json.loads(archive.read("metrics.json"))
        quality = json.loads(archive.read("data_quality.json"))

        table = pd.read_parquet(io.BytesIO(archive.read("features.parquet")))
        model = joblib.load(io.BytesIO(archive.read("model.joblib")))

    scores = subscriber_scores(model, table.drop(columns="churned"))
    assert len(scores) == 600 and scores["subscriber_key"].is_unique
    assert scores["subscriber_key"].equals(table["subscriber_key"])
    assert scores["risk_score"].between(0, 1).all()
    assert scores["risk_score"].tolist() == model.predict_proba(table[list(FEATURE_COLUMNS)])[:, 1].tolist()

    assert metrics["split_sizes"] == {"train": 360, "validation": 120, "test": 120}
    assert set(metrics["validation"]) == {"logistic_regression", "random_forest"}
    assert 0 <= metrics["test"]["average_precision"] <= 1
    assert quality["positive_labels"] == 120
    assert quality["missing_cdr_days"] == []
    for key in ("duplicate_rows", "invalid_rows", "received_at_or_after_cutoff"):
        assert quality[key] == 1
    assert quality["rows_read"] == quality["accepted_rows"] + 3
