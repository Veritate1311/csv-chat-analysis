"""Data Ingestion, Cleaning + Profiling Agent.

- Reads CSV (UTF-8, latin-1 fallback), normalizes column names.
- Cleans the data before analysis: trims text, drops empty rows/columns and
  exact duplicates, coerces numeric/date-like columns to proper dtypes.
- Classifies each column: numerical / categorical / date.
- Computes per-column stats deterministically with Pandas (no LLM).
"""
import logging
import warnings
import pandas as pd
from io import BytesIO

logger = logging.getLogger(__name__)


def ingest_csv(file_content: bytes, filename: str) -> tuple[str, pd.DataFrame]:
    """Parse raw bytes into a validated DataFrame."""
    if not filename.lower().endswith(".csv"):
        raise ValueError(f"File must be a .csv: {filename}")

    try:
        df = pd.read_csv(BytesIO(file_content), encoding="utf-8")
    except UnicodeDecodeError:
        df = pd.read_csv(BytesIO(file_content), encoding="latin-1")

    if df.empty:
        raise ValueError("CSV is empty")
    if len(df.columns) == 0:
        raise ValueError("CSV has no columns")

    # normalize column names: strip + spaces->underscore
    df.columns = (
        df.columns.astype(str).str.strip().str.replace(r"\s+", "_", regex=True)
    )
    logger.info(f"Ingested {filename}: {df.shape[0]} rows x {df.shape[1]} cols")
    return filename, df


def clean_dataframe(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Clean data before analysis. Returns (cleaned_df, report).

    Choices (documented in ASSUMPTIONS.md):
    - Trim whitespace from text cells; treat ''/'na'/'null'/'none' as missing.
    - Drop fully-empty rows and fully-empty columns.
    - Remove exact duplicate rows.
    - Coerce object columns that are >=90% numeric to numbers, and >=90%
      date-parseable (non-numeric) to datetime.
    - Missing values are KEPT as NULL (not imputed) so aggregates stay honest;
      they are reported per column. Outliers are reported, not removed.
    """
    report = {"rows_before": int(len(df)), "cols_before": int(df.shape[1])}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")

        # trim text + normalize blank-like tokens to NaN
        obj_cols = df.select_dtypes(include="object").columns
        for c in obj_cols:
            df[c] = df[c].astype(str).str.strip()
            df[c] = df[c].mask(df[c].str.lower().isin(["", "na", "n/a", "null", "none", "nan"]))

        df = df.dropna(axis=0, how="all").dropna(axis=1, how="all")

        before_dupes = len(df)
        df = df.drop_duplicates()
        report["duplicates_removed"] = int(before_dupes - len(df))

        # coerce types
        coerced = []
        for c in df.select_dtypes(include="object").columns:
            non_null = df[c].dropna()
            if len(non_null) == 0:
                continue
            num = pd.to_numeric(non_null, errors="coerce")
            if num.notna().mean() >= 0.9:
                df[c] = pd.to_numeric(df[c], errors="coerce")
                coerced.append(f"{c}->numeric")
                continue
            dt = pd.to_datetime(non_null, errors="coerce")
            if dt.notna().mean() >= 0.9:
                df[c] = pd.to_datetime(df[c], errors="coerce")
                coerced.append(f"{c}->date")

        df = df.reset_index(drop=True)

    report.update(
        rows_after=int(len(df)),
        cols_after=int(df.shape[1]),
        coerced=coerced,
        total_missing=int(df.isna().sum().sum()),
        missing_by_column={c: int(df[c].isna().sum()) for c in df.columns if df[c].isna().any()},
    )
    logger.info(
        f"Cleaned: {report['rows_before']}->{report['rows_after']} rows, "
        f"{report['duplicates_removed']} dupes removed, coerced {coerced}"
    )
    return df, report


def classify_column(s: pd.Series, n_rows: int) -> str:
    """Return 'numerical' | 'categorical' | 'date'."""
    non_null = s.dropna()
    if len(non_null) == 0:
        return "categorical"

    # date detection (suppress noisy pandas inference warnings)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            parsed = pd.to_datetime(non_null, errors="coerce")
            if parsed.notna().mean() >= 0.9 and not pd.api.types.is_numeric_dtype(non_null):
                return "date"
        except Exception:
            pass

    # numeric detection
    coerced = pd.to_numeric(non_null, errors="coerce")
    if coerced.notna().mean() >= 0.9:
        uniq = int(non_null.nunique())
        # low-cardinality numeric acting as a label/code -> categorical
        if uniq <= 20 and (uniq / max(n_rows, 1)) < 0.05:
            return "categorical"
        return "numerical"

    return "categorical"


def column_stats(s: pd.Series, col_type: str) -> dict:
    """Per-column statistics. All math via Pandas/numpy."""
    out = {
        "missing": int(s.isna().sum()),
        "missing_pct": round(float(s.isna().mean()) * 100, 2),
        "unique": int(s.nunique()),
    }

    if col_type == "numerical":
        x = pd.to_numeric(s, errors="coerce").dropna()
        if len(x) == 0:
            return out
        q1, q3 = float(x.quantile(0.25)), float(x.quantile(0.75))
        iqr = q3 - q1
        out.update(
            min=float(x.min()),
            max=float(x.max()),
            mean=round(float(x.mean()), 3),
            median=float(x.median()),
            std=round(float(x.std()), 3) if len(x) > 1 else 0.0,
            q1=q1, q3=q3, iqr=round(iqr, 3),
            # Tukey fences: [Q1 - 1.5*IQR, Q3 + 1.5*IQR]
            outliers=int(((x < q1 - 1.5 * iqr) | (x > q3 + 1.5 * iqr)).sum()),
            skew=round(float(x.skew()), 3) if len(x) > 2 else 0.0,
        )
    else:  # categorical / date
        vc = s.astype(str).value_counts().head(5)
        out.update(
            top_values={str(k): int(v) for k, v in vc.items()},
            mode=str(s.mode().iloc[0]) if not s.mode().empty else None,
        )
    return out


def profile_dataset(filename: str, df: pd.DataFrame) -> dict:
    """Build the full profile: columns+types+stats, preview, dimensions."""
    n_rows = len(df)
    columns = []
    for col in df.columns:
        ctype = classify_column(df[col], n_rows)
        columns.append({
            "name": str(col),
            "type": ctype,
            "stats": column_stats(df[col], ctype),
        })

    # 5-row preview as list of dicts (stringified for safe JSON)
    preview = df.head(5).astype(object).where(pd.notna(df.head(5)), None)
    preview_records = preview.to_dict("records")

    profile = {
        "filename": filename,
        "rows": n_rows,
        "cols": len(df.columns),
        "columns": columns,
        "preview": preview_records,
    }
    logger.info(f"Profiled {filename}: {len(columns)} columns")
    return profile
