"""Kamp live stream: GMV per 10-minute block + top 3 products.

GMV = qty * unit_price - discount   (discount is a LINE total, not per unit)
Headline GMV = completed + refunded. Net GMV = completed only. Cancelled excluded.

Run: python analysis.py
"""
import json
from pathlib import Path
from datetime import date, timedelta, timezone

import matplotlib

matplotlib.use("Agg")  # file output only, no window
import matplotlib.pyplot as plt
import pandas as pd

DATA = Path(__file__).parent / "data" / "kamp-live-orders-sample.csv"
OUT = Path(__file__).parent / "output"

STREAM_START = pd.Timestamp("2026-11-14T19:00:00-05:00")
STREAM_END = pd.Timestamp("2026-11-14T22:00:00-05:00")
BLOCK = "10min"

TZ = timezone(timedelta(hours=-5))

# Every exclusion/fix gets appended here so the write-up can show raw -> final.
LOG: list[tuple[str, int]] = []


def load() -> pd.DataFrame:
    # Read everything as str so pandas doesn't silently coerce "$6.00" or "" for you.
    return pd.read_csv(DATA, dtype=str, keep_default_na=False)


def to_money(s: pd.Series) -> pd.Series:
    """'$1,200.00' / ' $6.00 ' -> float. Unparseable -> NaN."""
    return pd.to_numeric(s.str.replace(r"[$,\$]", "", regex=True), errors="coerce")


def clean(df: pd.DataFrame) -> pd.DataFrame:
    LOG.append(("raw rows", len(df)))

    before = df["status"].copy()
    df["status"] = df["status"].str.strip().str.lower()
    LOG.append(("status normalized", int((before != df["status"]).sum())))

    df["unit_price"] = to_money(df["unit_price"])
    df["discount"] = to_money(df["discount"].replace("", "0"))

    bad = df["unit_price"].isna() | df["discount"].isna()
    LOG.append(("dropped: unparseable unit_price/discount", int(bad.sum())))
    df = df[~bad]

    # Blank qty (KO-11100): order exists and completed, so 1 is the minimum valid value.
    df["qty"] = pd.to_numeric(df["qty"].str.strip(), errors="coerce")
    missing = df["qty"].isna()
    LOG.append(("qty filled with 1 (blank)", int(missing.sum())))
    df["qty"] = df["qty"].fillna(1).astype(int)

    # Two formats in the export; the US-format row has no tz, so assume the stream's -05:00.
    raw = df["timestamp"].str.strip()
    iso = pd.to_datetime(raw, format="ISO8601", utc=True, errors="coerce").dt.tz_convert(TZ)
    us = pd.to_datetime(raw, format="%m/%d/%Y %I:%M %p", errors="coerce").dt.tz_localize(TZ)
    df["timestamp"] = iso.fillna(us)
    LOG.append(("timestamp: ISO format", int(iso.notna().sum())))
    LOG.append(("timestamp: US format, localized to -05:00", int((iso.isna() & us.notna()).sum())))
    nat = df["timestamp"].isna()
    assert not nat.any(), f"unparsed timestamps:\n{df.loc[nat, ['order_id', 'timestamp']]}"

    n_before = len(df)
    df = df.drop_duplicates().copy()
    LOG.append(("dropped: exact duplicates", n_before - len(df)))

    # drop_duplicates only catches identical rows; same order_id with different values is a conflict.
    dupe_ids = df["order_id"].duplicated(keep=False)
    assert not dupe_ids.any(), f"order_id reused with differing rows:\n{df[dupe_ids].sort_values('order_id')}"

    # Window rule rather than ID rule: catches KO-TEST1 plus any other pre/post-stream row.
    is_test_id = df["order_id"].str.upper().str.startswith("KO-TEST")
    outside = (df["timestamp"] < STREAM_START) | (df["timestamp"] >= STREAM_END)

    assert not (is_test_id & ~outside).any(), (
        f"test order inside stream window:\n{df.loc[is_test_id & ~outside]}"
    )

    LOG.append(("dropped: outside stream window (incl. test order)", int(outside.sum())))
    df = df[~outside].copy()

    cancelled = df["status"] == "cancelled"
    LOG.append(("dropped: cancelled", int(cancelled.sum())))
    df = df[~cancelled].copy()

    unexpected = set(df["status"]) - {"completed", "refunded"}
    assert not unexpected, f"unexpected status values: {unexpected}"

    df["line_gmv"] = (df["qty"] * df["unit_price"] - df["discount"]).round(2)

    neg = df["line_gmv"] < 0
    assert not neg.any(), f"discount exceeds line total:\n{df.loc[neg, ['order_id', 'qty', 'unit_price', 'discount', 'line_gmv']]}"

    LOG.append(("final rows", len(df)))
    return df


def gmv_by_block(df: pd.DataFrame) -> pd.DataFrame:
    out = (
        df.assign(
            block=df["timestamp"].dt.floor(BLOCK),
            net=df["line_gmv"].where(df["status"] == "completed", 0),
        )
        .groupby("block")
        .agg(gmv=("line_gmv", "sum"), net_gmv=("net", "sum"))
    )
    # Reindex so blocks with no sales show 0 instead of disappearing.
    grid = pd.date_range(STREAM_START, STREAM_END, freq=BLOCK, inclusive="left").tz_convert(TZ)
    out = out.reindex(grid, fill_value=0).rename_axis("block_start").round(2)

    assert len(out) == 18, len(out)
    assert abs(out["gmv"].sum() - df["line_gmv"].sum()) < 0.01, "rows fell outside the block grid"
    return out


def top_products(df: pd.DataFrame, n: int = 3) -> pd.DataFrame:
    # Same product_id under two spellings would split into two groups and understate GMV.
    names_per_id = df.groupby("product_id")["product_name"].nunique()
    assert (names_per_id == 1).all(), f"product_id with multiple names:\n{names_per_id[names_per_id > 1]}"

    ranking = (
        df.assign(net=df["line_gmv"].where(df["status"] == "completed", 0))
        .groupby(["product_id", "product_name"], as_index=False)
        .agg(gmv=("line_gmv", "sum"), net_gmv=("net", "sum"), units=("qty", "sum"))
        .sort_values(["gmv", "product_id"], ascending=[False, True], ignore_index=True)
        .round(2)
    )
    ranking.index += 1  # rank 1, 2, 3 instead of 0, 1, 2

    print(f"Top {n} by headline GMV:\n{ranking.head(n)}\n")

    # Check: does net change the top n?
    by_net = ranking.sort_values(["net_gmv", "product_id"], ascending=[False, True])
    top_gmv = ranking["product_id"].head(n).tolist()
    top_net = by_net["product_id"].head(n).tolist()
    if top_gmv == top_net:
        print(f"Net GMV gives the same top {n}, in the same order.")
    else:
        print(f"Net GMV changes the top {n}: {top_gmv} -> {top_net}")

    return ranking


def reconcile(df: pd.DataFrame, blocks: pd.DataFrame, products: pd.DataFrame) -> None:
    line_net = df["line_gmv"].where(df["status"] == "completed", 0)

    for col, line_total in [("gmv", df["line_gmv"].sum()), ("net_gmv", line_net.sum())]:
        b, p, l = (round(x, 2) for x in (blocks[col].sum(), products[col].sum(), line_total))
        assert b == p == l, f"{col} mismatch: blocks={b} products={p} lines={l}"
        print(f"{col:>8}: ${l:,.2f}  (blocks = products = lines ✓)")

    # Raw -> final: every row is either kept or dropped with a logged reason.
    print("\nRaw -> final reconciliation")
    for label, count in LOG:
        print(f"  {label:<50} {count:>6}")

    counts = dict(LOG)
    dropped = sum(c for label, c in LOG if label.startswith("dropped:"))
    assert counts["raw rows"] - dropped == counts["final rows"] == len(df), (
        f"raw {counts['raw rows']} - dropped {dropped} != final {counts['final rows']} (df has {len(df)})"
    )
    print(f"  {'raw - dropped = final':<50} {counts['raw rows']} - {dropped} = {counts['final rows']} ✓")


def plot_blocks(blocks: pd.DataFrame, path: Path) -> None:
    """Stacked columns: net (completed) + refunded = headline GMV per block."""
    surface, grid, ink, ink2 = "#ffffff", "#e6e6e6", "#191919", "#666666"
    net_c, ref_c = "#257de0", "#f47230"  # categorical slots 1-2, validated adjacent pair

    refunded = blocks["gmv"] - blocks["net_gmv"]
    labels = blocks.index.strftime("%-H:%M")
    x = range(len(blocks))

    fig, ax = plt.subplots(figsize=(11, 5), dpi=200, facecolor=surface)
    ax.set_facecolor(surface)
    # edgecolor = surface gives the 2px gap between segments and between bars
    kw = dict(width=0.62, edgecolor=surface, linewidth=1.5)
    ax.bar(x, blocks["net_gmv"], color=net_c, label="Completed (net GMV)", **kw)
    ax.bar(x, refunded, bottom=blocks["net_gmv"], color=ref_c, label="Refunded", **kw)

    # Direct-label only the peak, with its headline total.
    peak = int(blocks["gmv"].values.argmax())
    ax.annotate(f"${blocks['gmv'].iloc[peak]:,.0f}", (peak, blocks["gmv"].iloc[peak]),
                xytext=(0, 4), textcoords="offset points", ha="center", va="bottom",
                fontsize=9, color=ink, fontweight="bold")

    ax.set_xticks(list(x), labels, fontsize=8, color=ink2)
    ax.yaxis.set_major_formatter(matplotlib.ticker.StrMethodFormatter("${x:,.0f}"))
    ax.tick_params(axis="y", labelsize=8, colors=ink2, length=0)
    ax.tick_params(axis="x", length=0)
    ax.grid(axis="y", color=grid, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(grid)

    ax.set_xlabel("10-minute block start (ET, Nov 14 2026)", fontsize=9, color=ink2)
    ax.set_title("GMV per 10-minute block (full bar = headline GMV, after discounts)",
                 loc="left", fontsize=12, color=ink, pad=28)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, frameon=False,
              fontsize=9, labelcolor=ink2, handlelength=1, borderaxespad=0.2)

    fig.tight_layout()
    fig.savefig(path, facecolor=surface)
    plt.close(fig)


def write_dashboard(df: pd.DataFrame, blocks: pd.DataFrame, products: pd.DataFrame, path: Path) -> None:
    """Inject the computed numbers into dashboard_template.html -> one self-contained HTML file."""
    net_rank = products["net_gmv"].rank(ascending=False, method="first").astype(int)
    data = {
        "totals": {"gmv": round(blocks["gmv"].sum(), 2), "net": round(blocks["net_gmv"].sum(), 2), "orders": len(df)},
        "blocks": [
            {"t": t.strftime("%H:%M"), "end": (t + pd.Timedelta(BLOCK)).strftime("%H:%M"), "gmv": r.gmv, "net": r.net_gmv}
            for t, r in blocks.iterrows()
        ],
        "products": [
            {"name": r.product_name, "gmv": r.gmv, "net": r.net_gmv, "units": int(r.units), "net_rank": int(net_rank[i])}
            for i, r in products.iterrows()
        ],
        "log": LOG,
        "source": DATA.name,
        "generated": date.today().isoformat(),
    }
    template = (Path(__file__).parent / "dashboard_template.html").read_text()
    path.write_text(template.replace("__DATA__", json.dumps(data)))


def main() -> None:
    df = clean(load())
    blocks = gmv_by_block(df)
    products = top_products(df)
    reconcile(df, blocks, products)

    OUT.mkdir(exist_ok=True)
    blocks.to_csv(OUT / "gmv_by_block.csv")
    plot_blocks(blocks, OUT / "gmv_by_block.png")
    products.to_csv(OUT / "gmv_by_product.csv")
    write_dashboard(df, blocks, products, OUT / "dashboard.html")
    print(blocks)
    print(products.head(3))


if __name__ == "__main__":
    main()
