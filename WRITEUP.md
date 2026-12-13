# Kamp live stream: $44.7K GMV, peak at 20:30, and refunds decide the #2 product

Christopher Bouda · Dec 13, 2026

**Interactive dashboard:** https://claude.ai/artifact/1kSrGxZs2wGJizH4UckLr1 (also generated locally as `output/dashboard.html`)

## 1. Summary

**Context.** The 3-hour stream (19:00–22:00 ET, Nov 14 2026) produced 2,002 raw order rows across
8 products. GMV is qty × unit_price − discount. The discount column is a line total, not per unit:
every non-zero discount is exactly 10%, 15% or 25% of qty × unit_price.

- **Q1. GMV per 10-minute block.** *Answer:* $44,713 headline GMV ($42,130 net of refunds) across 18
  blocks. Sales open at $1,498, peak at $3,459 in the 20:30 block, dip to $1,580 at 21:20, and
  recover to $2,623 in the final block.
- **Q2. Top 3 products by GMV.** *Answer:* Watercolor Pan Kit ($12,758), Mini Easel Bundle ($6,933),
  Glitter Gel Pen Set ($6,667). On net GMV, #2 and #3 swap: Gel Pens $6,299 vs Mini Easel $6,287.
- **Q3. Messy rows.** *Answer:* 113 rows removed (111 cancelled, 1 exact duplicate, 1 test order),
  4 fixed in place (price text, status casing, blank qty, US-format timestamp). Refunds (89 rows,
  $2,583) stay in headline GMV and are excluded from net. That is the only call that changes an answer.

**Outline.** §2.1–2.3 take each question in turn (method, result, takeaway). §3 lists what I'd
confirm with the team. Appendices A–D hold the full tables, the reconciliation log and the code.

---

## 2. Analysis

### 2.1 GMV per 10-minute block

**Method.** Each order's timestamp is floored to the start of its 10-minute block, and orders are
summed per block. The grid is fixed at 18 blocks covering the stream, 19:00 to 21:50 start times,
window [19:00, 22:00) ET. Blocks with no orders are kept as $0 so a gap in sales stays visible
instead of disappearing from the chart. All timestamps are in −05:00 (EST on Nov 14). Headline GMV
counts completed and refunded orders; net GMV counts completed orders only.

**Result.** ![GMV per block](output/gmv_by_block.png)
*GMV peaks at $3,459 in the 20:30 block and drops to $1,580 at 21:20. Refunds take 13.0% and 11.2%
of GMV in the 19:50 and 20:50 blocks, against 5.8% across the whole stream.*
Full table → Appendix A.

**Takeaway.** The strongest stretch was 20:10–20:50, which brought in 27.8% of headline GMV in 22% of the stream's time.
Whatever was on screen then is the segment to repeat or move earlier in the next stream. The dip
at 21:20 is where attention or offers dropped off. The 19:50 and 20:50 blocks stand out for a
different reason: they sell, but a large share of those sales are refunded. I don't know what was
featured in those blocks. It's worth asking the producer, because a refund spike tied to one
product or one claim made on air is fixable and a timing pattern is not.

### 2.2 Top 3 products

**Method.** Orders are grouped by product_id, summing headline GMV, net GMV and units. Before
grouping, a check confirms each product_id has exactly one product name, so no product is split
across spelling variants. Ties are broken by product_id so the ranking is stable between runs.

**Result.**

| Rank | Product | Gross GMV | Net GMV | Units |
|---|---|---|---|---|
| 1 | Watercolor Pan Kit | $12,758.20 | $12,142.20 | 462 |
| 2 | Mini Easel Bundle | $6,932.60 | $6,286.60 | 206 |
| 3 | Glitter Gel Pen Set (24 ct) | $6,666.60 | $6,299.40 | 564 |

Full ranking → Appendix B.

**Takeaway.** #2 and #3 swap places between headline and net GMV. The Mini Easel carries
$646 in refunds (9.3% of its gross, the highest of any product), enough to drop it below the
Glitter Gel Pen Set once refunds are removed.
The brief's definition, sales after discounts, subtracts discounts only, so the answer to Q2 is the
headline ranking above. For deciding what to feature in the next stream I'd use the **net**
ranking, because a product that sells and then comes back isn't a win to repeat. Showing both
side by side makes the refund problem its own finding instead of hiding it in one number.
Gel Pens lead on units (564) but not on GMV: high volume at a low price point, which makes them a
good add-on or bundle item rather than a hero product.

### 2.3 How the messy rows were handled

**Principle.** Keep a row if it was a real sale during the stream. Fix format problems instead of
dropping rows, and log every change with a count so raw rows reconcile to final rows.

| Issue | Rows | Example | Decision | Reason | GMV impact |
|---|---|---|---|---|---|
| Cancelled | 111 | | Excluded | A cancelled order never became a sale, so it has no place in GMV or net GMV. | $2,519.90 removed |
| Refunded | 89 | | In headline, out of net | The brief defines GMV as "sales after discounts", and discounts are the only deduction it names. A refunded order was still a sale in its block, so it stays in headline GMV. Net GMV removes it to show what the brand kept. | $2,582.60 (gross − net) |
| Exact duplicate | 1 | KO-10301 | Kept one copy | Every field matches after cleaning, so this is the same order exported twice, not a second purchase. | $16.00 off gross; $0 on net (refunded) |
| Test order | 1 | KO-TEST1, 18:41 | Excluded | Dropped by the stream-window rule, not by ID. The window catches any pre-stream order however it's named, and the analysis needs the window anyway. An assert confirms no `KO-TEST` ID falls inside the stream. | $12.00 removed |
| Blank qty | 1 | KO-11100 | Filled with 1 | The order exists and has a price, and 1 is the minimum for a placed order, so this is a conservative lower bound. Dropping the row would understate GMV by more. | $6.00 (counted at qty 1) |
| Price as text | 1 | KO-10700, `$6.00` | Parsed | Formatting only; the value is unambiguous. | none (kept) |
| Status case/space | 1 | KO-10900, `" Completed "` | Normalized | Left as is, it wouldn't match `"completed"`: the order would count in headline but drop out of net GMV, and the cancelled filter could miss variants like this. | $19.00 at stake |
| US-format timestamp, no tz | 1 | KO-11300, `11/14/2026 08:47 PM` | Assumed −05:00 | Every other row is −05:00 and 20:47 is mid-stream, so it lands in the 20:40 block. Read as −04:00 it would shift to 19:40; read as UTC it would fall before the stream and be dropped. −05:00 is the only reading consistent with the rest of the export. | $6.00 in 20:40 |

**Safeguards.** The pipeline asserts on conditions that would catch new mess in the next export:
unexpected status values, an order_id appearing twice with different values, negative line GMV, more
than one name per product_id, any unparsed timestamp, and block total = product total = row total
to the cent for both GMV and net GMV. Every removal is logged, and raw − dropped = final is checked
in code. Reconciliation log → Appendix C.

**The call that matters.** Of all these decisions, refunds are the only one that changes an
answer: they reorder the top 3. Setting cancellations aside (no reading of "sales" includes them), every other fix moves GMV
by $19 or less and changes no ranking.
I'd lead with net GMV when the question is what to sell again, and use headline GMV when the
question is how much the stream drove at the moment of purchase. That fits a live-performance
view, but only alongside the refund rate, because otherwise it rewards products that get returned.

## 3. Caveats / what I'd ask the team

- **Export timezone.** Every row but one carries −05:00. I'd confirm that's the stream's local time
  and that the one naive timestamp came from the same system.
- **Refunds are treated as full.** The export has no refunded amount or quantity, so each refunded
  line is removed from net in full. If some were partial, net GMV is understated.
- **Refund timing.** The export doesn't say when a refund happened, so refunds count against the
  block of the original purchase, not the block where the refund was processed.
- **Discount semantics.** "Line total" is inferred from the data (every discount is exactly 10%, 15%
  or 25% of the line). Worth confirming against the export's schema before reusing the pipeline.

---

## Appendix A: GMV per block (table)

Supports §2.1. Block = 10-minute window starting at the time shown (ET).

| Block | Headline GMV | Net GMV | Refunded |
|---|---|---|---|
| 19:00 | $1,497.60 | $1,468.50 | $29.10 |
| 19:10 | $2,362.90 | $2,308.90 | $54.00 |
| 19:20 | $2,451.75 | $2,341.65 | $110.10 |
| 19:30 | $3,279.05 | $3,113.05 | $166.00 |
| 19:40 | $2,743.70 | $2,687.60 | $56.10 |
| 19:50 | $2,718.75 | $2,364.10 | $354.65 |
| 20:00 | $2,374.35 | $2,306.35 | $68.00 |
| 20:10 | $2,917.25 | $2,681.25 | $236.00 |
| 20:20 | $2,907.70 | $2,747.70 | $160.00 |
| 20:30 | $3,458.55 | $3,219.55 | $239.00 |
| 20:40 | $3,161.50 | $3,086.10 | $75.40 |
| 20:50 | $2,265.60 | $2,010.80 | $254.80 |
| 21:00 | $2,215.20 | $2,060.20 | $155.00 |
| 21:10 | $1,938.45 | $1,804.45 | $134.00 |
| 21:20 | $1,580.40 | $1,486.60 | $93.80 |
| 21:30 | $1,988.10 | $1,896.45 | $91.65 |
| 21:40 | $2,229.00 | $2,124.00 | $105.00 |
| 21:50 | $2,623.20 | $2,423.20 | $200.00 |
| **Total** | **$44,713.05** | **$42,130.45** | **$2,582.60** |

## Appendix B: Full product ranking

Supports §2.2. Ranked by headline GMV.

| Rank | Product | Headline GMV | Net GMV | Refunded | Units |
|---|---|---|---|---|---|
| 1 | Watercolor Pan Kit (P101) | $12,758.20 | $12,142.20 | $616.00 | 462 |
| 2 | Mini Easel Bundle (P103) | $6,932.60 | $6,286.60 | $646.00 | 206 |
| 3 | Glitter Gel Pen Set, 24 ct (P100) | $6,666.60 | $6,299.40 | $367.20 | 564 |
| 4 | Chunky Yarn 6 Pack (P104) | $5,452.70 | $5,078.70 | $374.00 | 251 |
| 5 | Paint Marker 12 Pack (P107) | $4,243.20 | $4,007.20 | $236.00 | 288 |
| 6 | Washi Tape Mega Pack (P102) | $3,656.70 | $3,427.20 | $229.50 | 413 |
| 7 | Embroidery Starter Kit (P106) | $2,598.25 | $2,560.25 | $38.00 | 138 |
| 8 | Sticker Sheet Grab Bag (P105) | $2,404.80 | $2,328.90 | $75.90 | 410 |

## Appendix C: Reconciliation log

Supports §2.3. Printed by `python analysis.py`. "Dropped" lines are removals; the rest are in-place fixes.

```
raw rows                                             2002
status normalized                                       1
dropped: unparseable unit_price/discount                0
qty filled with 1 (blank)                               1
timestamp: ISO format                                2001
timestamp: US format, localized to -05:00               1
dropped: exact duplicates                               1
dropped: outside stream window (incl. test order)       1
dropped: cancelled                                    111
final rows                                           1889
raw - dropped = final                              2002 - 113 = 1889 ✓
```

Totals agree three ways (sum of blocks = sum of products = sum of rows) for both headline
($44,713.05) and net ($42,130.45) GMV.

## Appendix D: Code

`analysis.py` (Python, pandas + matplotlib). Run `python analysis.py`; outputs go to `output/`.

`load()` reads every column as text so no value is silently coerced. `clean()` fixes formats, removes
rows and logs each step with a count, asserting on anything unexpected. `gmv_by_block()` and
`top_products()` aggregate headline and net GMV. `reconcile()` checks that the three totals match to
the cent and that raw − dropped = final. `plot_blocks()` writes the chart used in §2.1.
