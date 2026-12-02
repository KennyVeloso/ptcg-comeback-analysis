"""Export selected decision points and the acting player's view for each qualifying game."""
import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import build
from replay_decisions import decisions_for_game


def export_episode(item):
    eid, cases = item
    episode = build.loads(build.archive.read(f"{eid}.json"))
    games = {}
    for case in cases:
        anchors = [case["step"], case["leadStep"]]
        key = f'{eid}-{case["game"]}'
        games[key] = decisions_for_game(episode, case["game"], anchors)
    return eid, games


def export_all(path, jobs):
    cases = build.loads((build.DATA / "cases.json").read_bytes())
    by_episode = defaultdict(list)
    for case in cases:
        by_episode[case["episode"]].append(case)
    buckets = defaultdict(dict)
    with ProcessPoolExecutor(jobs, initializer=build.open_zip, initargs=(path,)) as pool:
        for eid, examples in pool.map(export_episode, sorted(by_episode.items()), chunksize=2):
            buckets[eid % 100].update(examples)
    total, available = 0, 0
    for bucket, games in buckets.items():
        build.save_json(build.DATA / "moves" / f"{bucket}.json", games)
        total += sum(map(len, games.values()))
        available += sum(bool(v) for v in games.values())
    print(f"{total:,} decisions across {available:,} of {len(cases):,} qualifying games")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    export_all(args.archive, args.jobs)
