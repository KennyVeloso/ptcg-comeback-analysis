-- Run against work/study.sqlite after running build.py.
SELECT COUNT(*) AS decided_games FROM games WHERE winner IN (0, 1);
SELECT COUNT(*) AS first_deficits, SUM(won) AS comeback_wins,
       ROUND(100.0 * AVG(won), 1) AS recovery_pct
FROM deficits;

SELECT reserveEnergy AS benched_energy, COUNT(*) AS games, SUM(won) AS wins,
       ROUND(100.0 * AVG(won), 1) AS recovery_pct
FROM deficits
GROUP BY reserveEnergy;

SELECT split, reserveEnergy AS benched_energy, COUNT(*) AS games,
       SUM(won) AS wins, ROUND(100.0 * AVG(won), 1) AS recovery_pct
FROM deficits
GROUP BY split, reserveEnergy
ORDER BY split, reserveEnergy;
