"""Summarize anonymous results from the EMpath paired conversation pilot."""

import argparse
from collections import Counter, defaultdict
import csv
from pathlib import Path
import statistics


MODES = ("emsense", "full")
BINARY = ("need_communicated", "need_understood", "accommodation", "task_resolved")
RATINGS = ("autonomy", "helpfulness")
COLUMNS = {"pair_id", "task_id", "order", "mode", *BINARY, *RATINGS}
TIMING_COLUMNS = {"pair_id", "order", "seconds", "status"}
TIME_LIMIT_SECONDS = 180


def read_timings(path):
    timings = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if set(reader.fieldnames or ()) != TIMING_COLUMNS or len(reader.fieldnames) != len(TIMING_COLUMNS):
            raise ValueError("Use the timing CSV exported by the facilitator form.")
        for row in reader:
            try:
                pair_id = row["pair_id"].strip()
                order, seconds = int(row["order"]), float(row["seconds"])
                status = row["status"]
                key = (pair_id, order)
                if None in row or not pair_id or order not in (1, 2) or key in timings:
                    raise ValueError
                if status not in ("confirmed", "timed_out") or not 0 <= seconds <= TIME_LIMIT_SECONDS:
                    raise ValueError
                if status == "timed_out" and seconds != TIME_LIMIT_SECONDS:
                    raise ValueError
            except (AttributeError, TypeError, ValueError):
                raise ValueError(f"Invalid timing on CSV line {reader.line_num}.") from None
            timings[key] = (status, seconds)
    return timings


def read_pairs(path, timings=None):
    pairs = defaultdict(dict)
    unmatched = dict(timings or {})
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None or set(reader.fieldnames) != COLUMNS or len(reader.fieldnames) != len(COLUMNS):
            raise ValueError("Use the column headers in empath/paired-results.csv.")
        for row in reader:
            try:
                pair_id, task_id, mode = (row[field].strip() for field in ("pair_id", "task_id", "mode"))
                if None in row or not pair_id or not task_id or mode not in MODES or mode in pairs[pair_id]:
                    raise ValueError
                trial = {field: int(row[field]) for field in ("order", *BINARY, *RATINGS)}
                if trial["order"] not in (1, 2):
                    raise ValueError
                if any(trial[field] not in (0, 1) for field in BINARY):
                    raise ValueError
                if any(trial[field] not in range(1, 6) for field in RATINGS):
                    raise ValueError
            except (AttributeError, TypeError, ValueError):
                raise ValueError(f"Invalid trial on CSV line {reader.line_num}.") from None
            trial["task_id"] = task_id
            trial["mutual_understanding"] = int(all(trial[field] for field in BINARY[:3]))
            if timing := unmatched.pop((pair_id, trial["order"]), None):
                trial["timing"] = timing
            pairs[pair_id][mode] = trial

    if unmatched:
        raise ValueError("A timing row does not match an outcome trial by pair code and trial order.")
    complete = []
    for pair_id, trials in pairs.items():
        if len(trials) == 1:
            continue
        first, second = (trials[mode] for mode in MODES)
        if first["order"] == second["order"] or first["task_id"] == second["task_id"]:
            raise ValueError(f"Pair {pair_id} needs two different tasks and orders.")
        complete.append(trials)
    return complete, len(pairs) - len(complete)


def summarize(pairs, incomplete, comparison_label="EMsense"):
    print(f"Complete pairs {len(pairs)} | Incomplete pairs excluded {incomplete}")
    if not pairs:
        return
    first = Counter(next(mode for mode in MODES if pair[mode]["order"] == 1) for pair in pairs)
    print(f"First condition — {comparison_label} {first['emsense']} | Full EMpath {first['full']}")
    print(f"{'Outcome':<21} {comparison_label:>10} {'Full':>9} {'Better':>9} {'Same':>9} {'Worse':>9}")
    for outcome in ("mutual_understanding", *BINARY, *RATINGS):
        sense = [pair["emsense"][outcome] for pair in pairs]
        full = [pair["full"][outcome] for pair in pairs]
        if outcome in RATINGS:
            left, right = (format(statistics.median(values), "g") for values in (sense, full))
        else:
            left, right = (f"{sum(values)}/{len(pairs)}" for values in (sense, full))
        change = Counter((b > a) - (b < a) for a, b in zip(sense, full))
        print(f"{outcome.replace('_', ' '):<21} {left:>10} {right:>9} {change[1]:>9} {change[0]:>9} {change[-1]:>9}")
    print(f"Better, same and worse compare full EMpath to {comparison_label} within each pair. Ratings are medians.")


def summarize_timing(pairs, comparison_label="EMsense"):
    timed = [pair for pair in pairs if all("timing" in pair[mode] for mode in MODES)]
    print(f"\nCommunication timing | Complete outcome pairs timed in both conditions {len(timed)}/{len(pairs)}")
    labeled_modes = ((comparison_label, "emsense"), ("Full EMpath", "full"))
    for label, mode in labeled_modes:
        counts = Counter(pair[mode].get("timing", ("missing",))[0] for pair in pairs)
        print(f"{label}: Confirmed {counts['confirmed']} | Timed out {counts['timed_out']} | Missing {counts['missing']}")

    observed = [pair for pair in timed if all(pair[mode]["timing"][0] == "confirmed" for mode in MODES)]
    print(f"Pairs confirmed in both conditions {len(observed)}")
    if not observed:
        return
    for label, mode in labeled_modes:
        times = [pair[mode]["timing"][1] for pair in observed]
        print(f"{label} observed seconds: Median {statistics.median(times):g} | Range {min(times):g}–{max(times):g}")
    deltas = [pair["full"]["timing"][1] - pair["emsense"]["timing"][1] for pair in observed]
    print(f"Median paired difference (Full EMpath minus {comparison_label}): {statistics.median(deltas):g} seconds")
    print("Elapsed-time summaries include only pairs confirmed in both conditions.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", type=Path)
    parser.add_argument("--timing", type=Path, help="Optional timing CSV from the facilitator form.")
    parser.add_argument("--caregiver-pilot", action="store_true", help="Label the common-context condition Comparison.")
    args = parser.parse_args()
    try:
        timings = read_timings(args.timing) if args.timing else None
        pairs, incomplete = read_pairs(args.csv_path, timings)
        comparison_label = "Comparison" if args.caregiver_pilot else "EMsense"
        summarize(pairs, incomplete, comparison_label)
        if args.timing:
            summarize_timing(pairs, comparison_label)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
