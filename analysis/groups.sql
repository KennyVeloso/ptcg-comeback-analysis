-- Each decided game contributes at most one observation.
SELECT CASE
         WHEN turn <= 6 THEN 'Turns 1–6'
         WHEN turn <= 10 THEN 'Turns 7–10'
         ELSE 'Turn 11+'
       END AS label,
       COUNT(*) AS n,
       SUM(won) AS wins
FROM deficits
GROUP BY label
ORDER BY MIN(turn);
