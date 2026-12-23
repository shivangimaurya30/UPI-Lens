-- Open outputs/upi.sqlite in a SQLite client or run python src/questions.py.
-- Q1. Which members have the greatest estimated count of technical declines?
SELECT impact_rank, member, months,
       ROUND(volume_m/1000,2) AS attempts_bn, ROUND(technical_m,2) AS est_technical_m,
       ROUND(100*technical_rate,3) AS technical_pct,
       ROUND(100*cumulative_technical_share,1) AS cumulative_pct
FROM leaderboard ORDER BY impact_rank LIMIT 10;

-- Q2. How much does weighting matter? The simple average weights each row equally.
SELECT ROUND(100*AVG(technical_rate),3) AS unweighted_pct,
       ROUND(100*SUM(technical_m)/SUM(volume_m),3) AS weighted_pct
FROM detail;

-- Q3. How stable is the top-three share under alternate sample definitions?
SELECT scope, members, ROUND(100*top3_volume_share,1) AS attempt_share_pct,
       ROUND(100*top3_technical_share,1) AS technical_share_pct
FROM sensitivity ORDER BY scope;

-- Q4. Separate changes in volume, technical rates and membership.
SELECT period, matched, ROUND(change_m,2) AS net_m,
       ROUND(volume_effect_m,2) AS volume_m, ROUND(rate_effect_m,2) AS rate_m,
       ROUND(membership_effect_m,2) AS membership_m
FROM bridge ORDER BY change_m DESC;

-- Q5. Which members moved the most in the peak month?
SELECT member, membership, ROUND(100*r0,2) AS previous_pct,
       ROUND(100*r1,2) AS current_pct, ROUND(change_m,2) AS change_m
FROM member_change
WHERE period = (SELECT period FROM monthly ORDER BY technical_m DESC LIMIT 1)
ORDER BY ABS(change_m) DESC LIMIT 5;

-- Q6. Does the same conclusion hold if rates were rounded to the nearest 0.01 pt?
-- Freeze the point-estimate top three, hold volumes fixed, and push their rates
-- down/up by half a basis point while doing the reverse for the other members.
WITH bounds AS (
 SELECT l.impact_rank, d.volume_m * MAX(0,d.technical_rate-0.00005) AS low_m,
        d.volume_m * MIN(1,d.technical_rate+0.00005) AS high_m
 FROM detail d JOIN leaderboard l USING(member)
), totals AS (
 SELECT SUM(CASE WHEN impact_rank<=3 THEN low_m ELSE 0 END) AS top_low,
        SUM(CASE WHEN impact_rank<=3 THEN high_m ELSE 0 END) AS top_high,
        SUM(CASE WHEN impact_rank>3 THEN low_m ELSE 0 END) AS rest_low,
        SUM(CASE WHEN impact_rank>3 THEN high_m ELSE 0 END) AS rest_high
 FROM bounds
)
SELECT ROUND(100*top_low/(top_low+rest_high),2) AS lower_pct,
       ROUND(100*top_high/(top_high+rest_low),2) AS upper_pct FROM totals;
