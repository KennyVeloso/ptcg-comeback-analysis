"""Build the SQLite study, public CSV and replay score timelines from the Kaggle zip."""
import argparse
import csv
import io
import json
import sqlite3
import zipfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from extract import extract_episode
from evaluate import evaluate

try:
    from orjson import loads
except ImportError:
    from json import loads

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs" / "data"
FIELDS = ("episode", "game", "player", "won", "turn", "step", "ownPrizes", "oppPrizes",
          "reserveEnergy", "maxDeficit", "leadTurn", "leadStep")


def open_zip(path):
    global archive
    archive = zipfile.ZipFile(path)


def read_episode(filename):
    return extract_episode(loads(archive.read(filename)))


def save_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    temp.replace(path)


def build(path, jobs):
    DATA.mkdir(parents=True, exist_ok=True)
    work = ROOT / "work"
    work.mkdir(exist_ok=True)
    with zipfile.ZipFile(path) as source:
        manifest = list(csv.DictReader(io.StringIO(source.read("manifest.csv").decode())))
        files = sorted(f for f in source.namelist() if f.endswith(".json"))
        if {int(Path(f).stem) for f in files} != {int(x["episode_id"]) for x in manifest}:
            raise ValueError("Manifest and archive contain different episodes")
    episodes = sorted((row["create_time"], int(row["episode_id"])) for row in manifest)
    cutoff = len(episodes) * 3 // 4
    test_ids = {eid for _, eid in episodes[cutoff:]}
    games, cases, excluded = [], [], Counter()
    with ProcessPoolExecutor(jobs, initializer=open_zip, initargs=(path,)) as pool:
        for i, (matches, rows, reason) in enumerate(pool.map(read_episode, files, chunksize=2), 1):
            games.extend(matches)
            cases.extend(rows)
            if reason:
                excluded[reason] += 1
            if i % 250 == 0:
                print(f"Read {i}/{len(files)} episodes", flush=True)
    with sqlite3.connect(work / "study.sqlite") as db:
        db.executescript("""
            DROP TABLE IF EXISTS deficits;
            DROP TABLE IF EXISTS games;
            CREATE TABLE games(episode INTEGER, game INTEGER, winner INTEGER, PRIMARY KEY(episode,game));
            CREATE TABLE deficits(
                episode INTEGER, game INTEGER, player INTEGER, won INTEGER, turn INTEGER, step INTEGER,
                ownPrizes INTEGER, oppPrizes INTEGER, reserveEnergy INTEGER, maxDeficit INTEGER,
                leadTurn INTEGER, leadStep INTEGER, split TEXT, PRIMARY KEY(episode,game)
            );
        """)
        db.executemany("INSERT INTO games VALUES (?,?,?)", games)
        for row in cases:
            row["split"] = "test" if row["episode"] in test_ids else "train"
        columns = [*FIELDS, "split"]
        db.executemany("INSERT INTO deficits VALUES (" + ",".join("?" for _ in columns) + ")",
                       ([row[k] for k in columns] for row in cases))
        db.row_factory = sqlite3.Row
        with (DATA / "first-deficits.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(columns)
            writer.writerows(db.execute("SELECT * FROM deficits ORDER BY episode, game"))
        groups = [dict(r) for r in db.execute(Path(__file__).with_name("groups.sql").read_text(encoding="utf-8"))]
        energy = [dict(r) for r in db.execute("""
            SELECT reserveEnergy, COUNT(*) AS n, SUM(won) AS wins
            FROM deficits GROUP BY reserveEnergy ORDER BY reserveEnergy
        """)]
        totals = db.execute("SELECT COUNT(*), SUM(won) FROM deficits").fetchone()
        decided = db.execute("SELECT COUNT(*) FROM games WHERE winner IN (0,1)").fetchone()[0]
        summary = dict(episodes=len(files), games=len(games), decided=decided, cohort=totals[0], wins=totals[1],
                       excluded=sum(excluded.values()), exclusions=dict(excluded), groups=groups, energy=energy,
                       holdout=evaluate(db), splitAt=episodes[cutoff][0])
    # Lead-changing win first so the landing example is the documented replay.
    cases.sort(key=lambda c: (not(c["episode"] == 126558458 and c["game"] == 1), c["episode"], c["game"]))
    save_json(DATA / "cases.json", cases)
    save_json(DATA / "summary.json", summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    build(args.archive, args.jobs)
