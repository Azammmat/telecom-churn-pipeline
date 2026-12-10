"""Create a small, reproducible TDG-shaped demo archive (stdlib only)."""

import argparse
import csv
import io
import json
import random
from datetime import date, timedelta
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


HEADER = ("record_id", "subscriber_key", "event_ts", "ingest_ts", "duration_sec", "bytes_down")
SEED = 42
SUBSCRIBERS = 600


def write_csv(archive, name, header, rows):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(header)
    writer.writerows(rows)
    archive.writestr(ZipInfo(name), stream.getvalue(), compress_type=ZIP_DEFLATED)


def generate(config_path, output):
    config = json.loads(config_path.read_text(encoding="utf-8"))["data"]
    cutoff = date.fromisoformat(config["cutoff"])
    observation = config["observation_days"]
    horizon = config["horizon_days"]
    start = cutoff - timedelta(days=observation)
    rng = random.Random(SEED)

    keys = [f"demo_{n:04d}" for n in range(SUBSCRIBERS)]
    churners = set(rng.sample(keys, SUBSCRIBERS // 5))
    truth = [
        (key, rng.randrange(observation, observation + horizon) if key in churners else -1)
        for key in keys
    ]
    baseline = {key: rng.uniform(0.2, 0.8) for key in keys}
    declines = {
        key: rng.uniform(0.35, 0.9) if key in churners else rng.uniform(0.65, 1.0)
        for key in keys
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    record = 0
    with ZipFile(output, "w") as archive:
        archive.writestr(ZipInfo("out/reference/passport.json"), json.dumps({
            "period_start": start.isoformat(),
            "period_days": observation + horizon,
            "seed": SEED,
        }))
        write_csv(archive, "out/reference/churn_truth.csv",
                  ("subscriber_key", "churn_day_index"), truth)

        for index in range(observation):
            day = start + timedelta(days=index)
            recent = index >= observation - config["recent_days"]
            rows = []
            for key in keys:
                chance = baseline[key] * (declines[key] if recent else 1)
                # One observation per subscriber at the start keeps both classes represented.
                if index == 0 or rng.random() < chance:
                    record += 1
                    rows.append((record, key, f"{day} 12:00:00", f"{day} 12:05:00",
                                 rng.randint(5, 360), rng.randint(200, 40_000)))

            if day == cutoff - timedelta(days=1):
                # Make all three exclusions visible in the quality panel.
                rows.append(rows[0])
                record += 1
                rows.append((record, keys[0], f"{day} 13:00:00", f"{cutoff} 00:00:00", 10, 100))
                record += 1
                rows.append((record, keys[0], "invalid", f"{day} 14:05:00", 10, 100))

            write_csv(archive, f"out/raw/cdr/dt={day}/cdr.csv", HEADER, rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config.json"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    generate(args.config, args.output)
    print(f"Generated {args.output} for {SUBSCRIBERS} synthetic subscribers")
