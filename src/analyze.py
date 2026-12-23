"""Build the SQLite database, analytical tables and standalone HTML report."""
import argparse
import json
from pathlib import Path
import sqlite3
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "remitters_2025.csv"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
# Only spelling and suffix variants are merged. Card products stay separate.
ALIASES = {
    "India Post Payments Bank Ltd.": "India Post Payments Bank Limited",
    "BANDHAN BANK LIMITED": "Bandhan Bank Limited",
    "Bandhan Bank limited": "Bandhan Bank Limited",
    "Bank Of India": "Bank of India",
}
RATES = {"approved_percent": "approval_rate", "bd_percent": "business_rate",
         "td_percent": "technical_rate"}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def prepare(raw):
    """Validate before loading. The September source serials are not keys."""
    require(not raw.isna().any().any(), "Missing source value")
    require(raw.year.astype(str).eq("2025").all(), "Unexpected year")
    require(raw.month.value_counts().to_dict() == {m: 50 for m in MONTHS},
            "Expected 50 observations in each of 12 months")
    d = pd.DataFrame(index=raw.index)
    for src, dest in [("id", "record_id"), ("sr_no", "source_rank")]:
        require(raw[src].astype(str).str.fullmatch(r"\d+").all(), f"Invalid {src}")
        d[dest] = raw[src].astype(int)
    require(d.record_id.is_unique, "Duplicate record id")
    require(d.source_rank.between(1, 50).all(), "Invalid serial")
    d["period"] = raw.month.map({m: f"2025-{i:02d}-01" for i, m in enumerate(MONTHS, 1)})
    d["source_member"] = raw.upi_remitter_banks.str.strip()
    require(d.source_member.ne("").all(), "Blank name")
    d["member"] = d.source_member.replace(ALIASES)
    require(not d.duplicated(["period", "member"]).any(), "Duplicate member in one month")
    volumes = raw.total_volume_in_mn.astype(str)
    require(volumes.str.fullmatch(r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?").all(),
            "Malformed volume")
    d["volume_m"] = pd.to_numeric(volumes.str.replace(",", "", regex=False))
    require(d.volume_m.gt(0).all(), "Nonpositive volume")
    for src, dest in RATES.items():
        require(raw[src].str.fullmatch(r"\d+(?:\.\d+)?%").all(), f"Malformed rate in {src}")
        d[dest] = pd.to_numeric(raw[src].str.rstrip("%")) / 100
        require(d[dest].between(0, 1).all(), f"Out-of-range rate in {src}")
    residual = (d[list(RATES.values())].sum(axis=1) - 1).abs()
    require(residual.max() < 0.000100001, "Rate sum outside one basis point")
    serial_issues = {}
    for month, group in d.groupby("period"):
        ranks = group.source_rank
        if not ranks.is_unique:
            serial_issues[month] = {
                "duplicated": sorted(set(ranks[ranks.duplicated()])),
                "missing": sorted(set(range(1, 51)) - set(ranks))}
    audit = {
        "observations": len(d), "months": d.period.nunique(),
        "source_names": d.source_member.nunique(), "members": d.member.nunique(),
        "always_present": int((d.groupby("member").size() == 12).sum()),
        "nonzero_rounding_residuals": int((residual > 1e-9).sum()),
        "max_residual_in_basis_points": round(float(residual.max())*10000, 5),
        "rows_with_100pct_approval": int((d.approval_rate == 1).sum()),
        "serial_issues": serial_issues,
    }
    return d.sort_values(["period", "volume_m"], ascending=[True, False]), audit


def load_sql(db, frame):
    db.executescript((ROOT / "sql" / "analysis.sql").read_text(encoding="utf-8"))
    frame.to_sql("observations", db, if_exists="append", index=False)
    results = {}
    for table, order in (("detail", "period, volume_rank"), ("monthly", "period"),
                         ("leaderboard", "impact_rank"), ("bridge", "period"),
                         ("member_change", "period, change_m DESC, member"),
                         ("sensitivity", "scope")):
        results[table] = pd.read_sql_query(f"SELECT * FROM {table} ORDER BY {order}", db)
    return results


def reconcile(results):
    by_month, by_member = results["monthly"], results["leaderboard"]
    for col in ("volume_m", "technical_m"):
        require(abs(by_month[col].sum() - by_member[col].sum()) < 1e-7, f"{col} totals differ")
    require(abs(by_member.technical_share.sum() - 1) < 1e-10, "Shares do not sum to 1")
    effects = results["bridge"].set_index("period")
    delta = by_month.set_index("period").technical_m.diff().dropna()
    require(delta.index.equals(effects.index), "Change periods incomplete")
    components = effects[["volume_effect_m", "rate_effect_m", "membership_effect_m"]]
    require((delta - components.sum(axis=1)).abs().max() < 1e-8, "Monthly bridge failed")


def render(results, target):
    # Only source facts and computed aggregates are embedded. No network is needed.
    cols = ["period", "member", "volume_m", "approval_rate", "business_rate", "technical_rate"]
    payload = {
        "rows": json.loads(results["detail"][cols].to_json(orient="values", double_precision=10)),
        "bridge": json.loads(results["bridge"].to_json(orient="records", double_precision=10)),
    }
    template = (ROOT / "src" / "report.html").read_text(encoding="utf-8")
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    require(template.count("__UPI_DATA__") == 1, "Expected one data placeholder")
    target.write_text(template.replace("__UPI_DATA__", data), encoding="utf-8")


def run(out, tables_only=False):
    frame, audit = prepare(pd.read_csv(SOURCE, dtype=str))
    db = sqlite3.connect(":memory:")
    try:
        results = load_sql(db, frame)
        reconcile(results)
        out.mkdir(parents=True, exist_ok=True)
        disk = sqlite3.connect(out / "upi.sqlite")
        try:
            db.backup(disk)
        finally:
            disk.close()
    finally:
        db.close()
    for name, data in results.items():
        data.to_csv(out / f"{name}.csv", index=False, float_format="%.10f")
    (out / "audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    if not tables_only:
        site = ROOT if out.resolve() == (ROOT / "outputs").resolve() else out
        render(results, site / "index.html")
    print(f"Validated {len(frame)} observations. All 11 monthly changes reconcile.")
    print(results["sensitivity"].to_string(index=False))
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "outputs")
    parser.add_argument("--tables-only", action="store_true", help="Skip offline HTML report")
    options = parser.parse_args()
    run(options.out, options.tables_only)
