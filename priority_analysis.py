"""
priority_analysis.py

Question: Do High priority RFIs really get answered faster than Medium
and Low ones?

For each priority (High, Medium, Low) this script shows:
  - number of Closed RFIs
  - average and median calendar days to answer
  - percent answered ON OR BEFORE date_required
  - number of Open RFIs past due as of 2026-10-30 (the data export date)

Rules (same as rfi_analysis.py):
  - Calendar days (weekends and holidays count).
  - Void RFIs are left out of every measure.
  - Past due = Open AND date_required is BEFORE 2026-10-30.

Only READS rfi_log.csv. Saves results to outputs/.
Run it with:  python priority_analysis.py
"""

from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")            # save charts to files without opening a window
import matplotlib.pyplot as plt

DATA_FILE = Path("rfi_log.csv")
OUTPUT_DIR = Path("outputs")
AS_OF = pd.Timestamp("2026-10-30")            # export date from README.md
PRIORITIES = ["High", "Medium", "Low"]        # fixed order, most urgent first
ALLOWED_DAYS = {"High": 3, "Medium": 7, "Low": 10}   # from README.md

OUTPUT_DIR.mkdir(exist_ok=True)

# ---------------------------------------------------------------------------
# Step 1: Load the data, convert date text into real dates, drop Void RFIs
# ---------------------------------------------------------------------------
df = pd.read_csv(DATA_FILE)
for col in ["date_submitted", "date_required", "date_answered"]:
    df[col] = pd.to_datetime(df[col], errors="coerce")
df = df[df["status"] != "Void"].copy()

# ---------------------------------------------------------------------------
# Step 2: Closed RFIs - days to answer and whether they were on time
# ---------------------------------------------------------------------------
closed = df[(df["status"] == "Closed") & df["date_answered"].notna()].copy()
# Calendar days from submitted to answered
closed["days_to_answer"] = (closed["date_answered"]
                            - closed["date_submitted"]).dt.days
# On time = answered on or before the due date
closed["on_time"] = closed["date_answered"] <= closed["date_required"]

summary = closed.groupby("priority").agg(
    closed_rfis=("days_to_answer", "size"),
    avg_days=("days_to_answer", "mean"),
    median_days=("days_to_answer", "median"),
    answered_on_time=("on_time", "sum"),
)
summary["pct_on_time"] = 100 * summary["answered_on_time"] / summary["closed_rfis"]

# ---------------------------------------------------------------------------
# Step 3: Open RFIs past due as of the export date
# ---------------------------------------------------------------------------
open_rfis = df[df["status"] == "Open"]
past_due = open_rfis[open_rfis["date_required"] < AS_OF]
summary["open_rfis"] = open_rfis.groupby("priority").size()
summary["open_past_due"] = past_due.groupby("priority").size()

# ---------------------------------------------------------------------------
# Step 4: Tidy the table and save it
# ---------------------------------------------------------------------------
summary = summary.reindex(PRIORITIES)          # High, Medium, Low order
summary[["open_rfis", "open_past_due"]] = (
    summary[["open_rfis", "open_past_due"]].fillna(0).astype(int))
summary.insert(0, "allowed_days", pd.Series(ALLOWED_DAYS))
summary = summary.round({"avg_days": 1, "median_days": 1, "pct_on_time": 0})
summary.index.name = "priority"
summary.to_csv(OUTPUT_DIR / "days_by_priority.csv")

print("Days to answer by priority (calendar days, Void excluded)\n")
print(summary.to_string())
print(f"\nPast due counted as of {AS_OF.date()}")

# ---------------------------------------------------------------------------
# Step 5: Bar chart - average days per priority, with the allowed time marked
# ---------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(8, 4.5), dpi=150)
x = range(len(PRIORITIES))
bars = ax.bar(x, summary["avg_days"], color="#257de0", width=0.55,
              label="Average days to answer")

# A short dark line across each bar at the allowed number of days
for i, p in enumerate(PRIORITIES):
    ax.hlines(ALLOWED_DAYS[p], i - 0.36, i + 0.36, color="#191919",
              linewidth=2.5, zorder=3,
              label="Allowed days (due date)" if i == 0 else None)

# Label each bar: average, and percent on time underneath
for i, p in enumerate(PRIORITIES):
    row = summary.loc[p]
    top = max(row["avg_days"], ALLOWED_DAYS[p])
    ax.text(i, top + 0.3,
            f"avg {row['avg_days']:.1f} days\n"
            f"{row['pct_on_time']:.0f}% on time  (n={int(row['closed_rfis'])})",
            ha="center", va="bottom", fontsize=9, color="#191919")

ax.set_xticks(list(x))
ax.set_xticklabels([f"{p}\n(due in {ALLOWED_DAYS[p]} days)" for p in PRIORITIES],
                   fontsize=10, color="#191919")
ax.set_ylabel("Calendar days", fontsize=9, color="#666666")
ax.set_title("Average days to answer by priority vs. allowed time",
             loc="left", fontsize=12, color="#191919")
ax.set_ylim(0, max(summary["avg_days"].max(), 10) * 1.4)
ax.legend(loc="upper left", frameon=False, fontsize=9)
# Quiet styling
ax.grid(axis="y", color="#e7e7e7", linewidth=0.8)
ax.set_axisbelow(True)
for side in ["top", "right", "left"]:
    ax.spines[side].set_visible(False)
ax.spines["bottom"].set_color("#cccccc")
ax.tick_params(colors="#666666", labelsize=9)
ax.tick_params(axis="x", length=0)
fig.text(0.01, 0.01, "Closed RFIs only; Void excluded. On time = answered on "
         "or before date_required.", fontsize=7.5, color="#666666")
fig.tight_layout(rect=(0, 0.03, 1, 1))
fig.savefig(OUTPUT_DIR / "days_by_priority.png")
plt.close(fig)
print("\nSaved outputs/days_by_priority.csv and outputs/days_by_priority.png")
