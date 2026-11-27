"""Compare the app's --samples output with notes made by hand."""
import csv
import sys


def evaluate(truth: list[dict], samples: list[dict]) -> dict:
    result = {"checks": 0, "false_free": 0, "missed_free": 0, "unmatched_free": 0}
    noted = {row["spot"] for row in truth}
    for sample in samples:
        # a spot the system invented has no hand note, so report it separately
        if sample["spot"] not in noted:
            result["unmatched_free"] += sample["counted_free"] == "True"
        t = float(sample["t"])
        for row in truth:
            if row["spot"] == sample["spot"] and float(row["start_s"]) <= t < float(row["end_s"]):
                expected = row["state"].strip().lower() == "free"
                got = sample["counted_free"] == "True"
                result["checks"] += 1
                result["false_free"] += got and not expected
                result["missed_free"] += expected and not got
                break
    return result


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: python evaluate.py truth.csv samples.csv")
    rows = []
    for path in sys.argv[1:]:
        with open(path, newline="") as f:
            rows.append(list(csv.DictReader(f)))
    print(evaluate(*rows))
