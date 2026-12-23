"""Write an accessible, standalone README chart from the SQL monthly results."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
with (ROOT / 'outputs' / 'monthly.csv').open(encoding='utf-8') as f:
    rows = list(csv.DictReader(f))

months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
rates = [float(r["technical_rate"]) * 100 for r in rows]
weighted = sum(float(r["technical_m"]) for r in rows) / sum(float(r["volume_m"]) for r in rows)*100
high, low = rates.index(max(rates)), rates.index(min(rates))


def x(i):
    return 102+74*i


def y(rate):
    return round(290-rate*320, 2)


svg = [
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 352" width="1000" height="352" role="img">',
    '<title>Monthly UPI technical decline rate in 2025</title>',
    f'<desc>Peak in {months[high]} at {rates[high]:.3f}%, low in {months[low]} at {rates[low]:.3f}%.</desc>',
    '<rect width="1000" height="352" fill="#f3f7f6" rx="14"/>',
    '<g font-family="Arial, sans-serif" fill="#12323D">',
    '<text x="36" y="43" font-size="23" font-weight="bold">Technical decline rate by month</text>',
    '<text x="36" y="68" fill="#4a6269" font-size="15">NPCI monthly top 50 sending members  /  2025</text>',
    f'<text x="962" text-anchor="end" y="44" fill="#006e66" font-size="22" font-weight="bold">{weighted:.3f}%</text>',
    '<text x="962" text-anchor="end" y="68" fill="#4a6269" font-size="15">Annual weighted rate</text>'
]
for step in range(4):
    tick=step/5
    svg.append(f'<line x1="82" x2="957" y1="{y(tick)}" y2="{y(tick)}" stroke="#cedbdb"/>')
    svg.append(f'<text x="70" y="{y(tick)+5}" font-size="14" fill="#4a6269" text-anchor="end">{tick:.1f}%</text>')
coords=" ".join(f"{x(i)},{y(r)}" for i,r in enumerate(rates))
svg.append(f'<polyline points="{coords}" fill="none" stroke="#00756B" stroke-width="3.4" stroke-linejoin="round"/>')
for i,rate in enumerate(rates):
    colour="#ac4415" if i==high else "#00756B"
    svg.append(f'<circle cx="{x(i)}" cy="{y(rate)}" r="5" fill="{colour}"/>')
    svg.append(f'<text x="{x(i)}" y="319" text-anchor="middle" fill="#4a6269" font-size="15">{months[i]}</text>')
    if i in [low,high]:
        ty=y(rate)+(-10 if i==high else 26)
        svg.append(f'<text x="{x(i)}" y="{ty}" text-anchor="middle" fill="{colour}" font-size="16" font-weight="bold">{rate:.3f}%</text>')
svg.append('</g></svg>')
(ROOT / "docs" / "trend.svg").write_text("\n".join(svg),encoding="utf-8")
