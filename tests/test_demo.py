import json
import os
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile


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

    assert metrics["split_sizes"] == {"train": 360, "validation": 120, "test": 120}
    assert set(metrics["validation"]) == {"logistic_regression", "random_forest"}
    assert 0 <= metrics["test"]["average_precision"] <= 1
    assert quality["positive_labels"] == 120
    assert quality["missing_cdr_days"] == []
    for key in ("duplicate_rows", "invalid_rows", "received_at_or_after_cutoff"):
        assert quality[key] == 1
    assert quality["rows_read"] == quality["accepted_rows"] + 3
