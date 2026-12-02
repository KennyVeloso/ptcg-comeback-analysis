"""Compare training-only recovery forecasts on later, whole episodes."""
import random
from collections import defaultdict
from statistics import mean


def interval_by_episode(contributions, seed=20261112):
    """Percentile interval for a ratio. Games in a series stay together."""
    groups = list(contributions.values())
    rng = random.Random(seed)
    ratios = []
    for _ in range(2000):
        sample = rng.choices(groups, k=len(groups))
        ratios.append(sum(x[0] for x in sample) / sum(x[1] for x in sample))
    ratios.sort()
    return [ratios[49], ratios[1949]]


def evaluate(db):
    prior = db.execute("SELECT AVG(won) FROM deficits WHERE split='train'").fetchone()[0]
    forecasts = []
    for columns in ("oppPrizes", "oppPrizes, reserveEnergy"):
        groups = db.execute(f"SELECT {columns}, SUM(won), COUNT(*) FROM deficits WHERE split='train' GROUP BY {columns}")
        # Ten observations at the training-set rate temper estimates in small cells.
        forecasts.append({tuple(r[:-2]): (r[-2] + 10 * prior) / (r[-1] + 10) for r in groups})
    losses = [[], [], []]
    delta = defaultdict(lambda: [0, 0])
    test = db.execute("SELECT episode, oppPrizes, reserveEnergy, won FROM deficits WHERE split='test'")
    for eid, prizes, energy, win in test:
        predictions = [prior, forecasts[0].get((prizes,), prior), forecasts[1].get((prizes, energy), prior)]
        scores = [(p - win) ** 2 for p in predictions]
        for bucket, score in zip(losses, scores):
            bucket.append(score)
        delta[eid][0] += scores[2] - scores[0]
        delta[eid][1] += 1
    recovery = dict((r[0], (r[1], r[2])) for r in db.execute("SELECT episode, SUM(won), COUNT(*) FROM deficits GROUP BY episode"))
    return dict(n=len(losses[0]), baseline=mean(losses[0]), prizeOnly=mean(losses[1]),
                model=mean(losses[2]), trainRate=prior, differenceCI=interval_by_episode(delta),
                overallRateCI=interval_by_episode(recovery))
