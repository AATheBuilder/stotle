#!/usr/bin/env python3
"""
Deterministic dataset profiler for CSV, TSV, Excel (.xlsx), and JSON files.
Eliminates LLM guesswork on schema, nulls, totals, distributions, correlations, and grouped metrics.

Usage:
  python analyze_data.py <file.csv|xlsx|json> [sheet_name] [--group <col>] [--agg <num_col>]
"""

import sys
from pathlib import Path
import pandas as pd


def main() -> None:
    raw = sys.argv[1:]
    if not raw:
        print("Usage: python analyze_data.py <file.csv|xlsx|json> [sheet_name] [--group <col>] [--agg <num_col>]")
        sys.exit(1)

    group_col = None
    agg_col = None
    pos = []
    i = 0
    while i < len(raw):
        if raw[i] == "--group" and i + 1 < len(raw):
            group_col = raw[i + 1]
            i += 2
        elif raw[i] == "--agg" and i + 1 < len(raw):
            agg_col = raw[i + 1]
            i += 2
        else:
            pos.append(raw[i])
            i += 1

    path = Path(pos[0])
    if not path.exists():
        print(f"ERROR: File not found: {path}")
        sys.exit(1)

    ext = path.suffix.lower()
    if ext in (".xlsx", ".xlsm", ".xls"):
        sheet = pos[1] if len(pos) > 1 else 0
        xl = pd.ExcelFile(path)
        print(f"EXCEL SHEETS: {xl.sheet_names} (profiling: {sheet})")
        df = xl.parse(sheet)
    elif ext == ".tsv":
        df = pd.read_csv(path, sep="\t")
    elif ext == ".json":
        df = pd.read_json(path)
    else:
        df = pd.read_csv(path)

    print(f"SHAPE: {df.shape[0]} rows x {df.shape[1]} columns")
    print("\n=== SCHEMA & NULLS ===")
    for col in df.columns:
        nulls = int(df[col].isna().sum())
        pct = (nulls / max(len(df), 1)) * 100.0
        uniq = int(df[col].nunique(dropna=True))
        print(f"- {col} ({df[col].dtype}): {nulls} nulls ({pct:.1f}%), {uniq} unique")

    num_cols = df.select_dtypes(include="number").columns.tolist()
    if num_cols:
        print("\n=== NUMERIC SUMMARY ===")
        for col in num_cols[:15]:
            s = df[col].dropna()
            if s.empty:
                continue
            print(
                f"- {col}: sum={s.sum():,.2f} | mean={s.mean():,.2f} | median={s.median():,.2f} "
                f"| min={s.min():,.2f} | max={s.max():,.2f} | p90={s.quantile(0.9):,.2f}"
            )

    cat_cols = [c for c in df.columns if c not in num_cols]
    if cat_cols:
        print("\n=== TOP CATEGORICAL VALUES ===")
        for col in cat_cols[:8]:
            vc = df[col].astype(str).value_counts().head(5)
            pairs = ", ".join(f"{k} ({v})" for k, v in vc.items())
            print(f"- {col}: {pairs}")

    if group_col and group_col in df.columns:
        print(f"\n=== GROUPBY: {group_col} ===")
        if agg_col and agg_col in df.columns:
            grp = df.groupby(group_col, dropna=False)[agg_col].agg(["count", "sum", "mean", "median"]).sort_values("sum", ascending=False).head(20)
            print(grp.to_string())
        else:
            print(df[group_col].value_counts(dropna=False).head(20).to_string())

    if len(num_cols) >= 2:
        corr = df[num_cols].corr(numeric_only=True)
        pairs = []
        for idx_a in range(len(num_cols)):
            for idx_b in range(idx_a + 1, len(num_cols)):
                c_val = corr.iloc[idx_a, idx_b]
                if pd.notna(c_val) and abs(c_val) >= 0.35:
                    pairs.append((abs(c_val), num_cols[idx_a], num_cols[idx_b], c_val))
        if pairs:
            pairs.sort(reverse=True)
            print("\n=== STRONG CORRELATIONS (|r| >= 0.35) ===")
            for _, a, b, val in pairs[:8]:
                print(f"- {a} <-> {b}: r = {val:+.3f}")

    print("\n=== SAMPLE ROWS (FIRST 5) ===")
    print(df.head(5).to_string(index=False))


if __name__ == "__main__":
    main()
