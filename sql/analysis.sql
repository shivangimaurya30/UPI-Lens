-- Each input row describes the sending member's activity for a whole month.
-- Volume and all estimated counts use millions. Rates are fractions, not percentages.
CREATE TABLE observations (
  record_id INTEGER PRIMARY KEY,
  period TEXT NOT NULL,
  source_rank INTEGER NOT NULL CHECK (source_rank BETWEEN 1 AND 50),
  source_member TEXT NOT NULL,
  member TEXT NOT NULL,
  volume_m REAL NOT NULL CHECK(volume_m > 0),
  approval_rate REAL NOT NULL CHECK(approval_rate BETWEEN 0 AND 1),
  business_rate REAL NOT NULL CHECK(business_rate BETWEEN 0 AND 1),
  technical_rate REAL NOT NULL CHECK(technical_rate BETWEEN 0 AND 1),
  UNIQUE(period,member)
);

-- Multiply each rate by its own denominator before aggregating.
CREATE VIEW detail AS
SELECT o.*,
       volume_m * approval_rate AS approved_m,
       volume_m * business_rate AS business_m,
       volume_m * technical_rate AS technical_m,
       COUNT(*) OVER (PARTITION BY member) AS observed_months,
       ROW_NUMBER() OVER (PARTITION BY period ORDER BY volume_m DESC, member) AS volume_rank
FROM observations o;

CREATE VIEW monthly AS
WITH totals AS (
  SELECT period, COUNT(*) AS members, SUM(volume_m) AS volume_m,
         SUM(approved_m) AS approved_m, SUM(business_m) AS business_m,
         SUM(technical_m) AS technical_m
  FROM detail GROUP BY period
)
SELECT *, approved_m / volume_m AS approval_rate, business_m / volume_m AS business_rate,
       technical_m / volume_m AS technical_rate,
       technical_m - LAG(technical_m) OVER (ORDER BY period) AS change_m
FROM totals;

-- A member appearing in only some months gets credit only for observed volume.
CREATE VIEW leaderboard AS
WITH annual AS (
  SELECT member, COUNT(*) AS months, SUM(volume_m) AS volume_m, SUM(technical_m) AS technical_m,
         SUM(approved_m) / SUM(volume_m) AS approval_rate,
         SUM(business_m) / SUM(volume_m) AS business_rate,
         SUM(technical_m) / SUM(volume_m) AS technical_rate
  FROM detail GROUP BY member
)
SELECT *, ROW_NUMBER() OVER w AS impact_rank,
       volume_m / SUM(volume_m) OVER () AS volume_share,
       technical_m / SUM(technical_m) OVER () AS technical_share,
       SUM(technical_m) OVER w / SUM(technical_m) OVER () AS cumulative_technical_share
FROM annual
WINDOW w AS (ORDER BY technical_m DESC, member ROWS UNBOUNDED PRECEDING);

-- Separate a change in volume from a change in rates, member by member.
-- Include both sides of a change in the membership of the top 50.
CREATE VIEW member_change AS
WITH calendar AS (
  SELECT period, LAG(period) OVER (ORDER BY period) AS prior FROM monthly
), pairs AS (
  SELECT c.period, c.prior, o.member
  FROM calendar c JOIN observations o ON o.period IN (c.period, c.prior)
  WHERE c.prior IS NOT NULL
  GROUP BY c.period, c.prior, o.member
), matched AS (
  SELECT p.*, old.volume_m AS v0, new.volume_m AS v1,
         old.technical_rate AS r0, new.technical_rate AS r1
  FROM pairs p
  LEFT JOIN observations old ON old.period = p.prior AND old.member = p.member
  LEFT JOIN observations new ON new.period = p.period AND new.member = p.member
)
SELECT period, prior, member, v0, v1, r0, r1,
       CASE WHEN v0 IS NULL THEN 'entered' WHEN v1 IS NULL THEN 'left'
            ELSE 'matched' END AS membership,
       COALESCE((v1 - v0) * r0, 0) AS volume_effect_m,
       COALESCE(v1 * (r1 - r0), 0) AS rate_effect_m,
       CASE WHEN v0 IS NULL THEN v1 * r1 WHEN v1 IS NULL THEN -v0 * r0
            ELSE 0 END AS membership_effect_m,
       COALESCE(v1 * r1, 0) - COALESCE(v0 * r0, 0) AS change_m
FROM matched;

CREATE VIEW bridge AS
SELECT period, prior, SUM(membership = 'matched') AS matched,
       SUM(volume_effect_m) AS volume_effect_m,
       SUM(rate_effect_m) AS rate_effect_m,
       SUM(membership_effect_m) AS membership_effect_m,
       SUM(change_m) AS change_m
FROM member_change
GROUP BY period, prior;

-- Sensitivity check. Recalculate the weighted rate and concentration on
-- a balanced panel and after removing the month with the most declines.
CREATE VIEW sensitivity AS
WITH sample AS (
  SELECT 'All observations' AS scope, * FROM detail
  UNION ALL SELECT 'Present all year', * FROM detail WHERE observed_months = 12
  UNION ALL SELECT 'Excluding peak month', * FROM detail
  WHERE period <> (SELECT period FROM monthly ORDER BY technical_m DESC, period LIMIT 1)
), agg AS (
  SELECT scope, member, SUM(volume_m) AS volume_m, SUM(technical_m) AS technical_m
  FROM sample GROUP BY scope, member
), ranked AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY scope ORDER BY technical_m DESC,member) AS pos
  FROM agg
)
SELECT scope, COUNT(*) AS members, SUM(volume_m) AS volume_m, SUM(technical_m) AS technical_m,
       SUM(technical_m) / SUM(volume_m) AS technical_rate,
       SUM(CASE WHEN pos <= 3 THEN volume_m ELSE 0 END) / SUM(volume_m) AS top3_volume_share,
       SUM(CASE WHEN pos <= 3 THEN technical_m ELSE 0 END) / SUM(technical_m) AS top3_technical_share
FROM ranked GROUP BY scope;
