"""Verify a full replay, including failed starts and negative controls."""

from collections import Counter
import json
from pathlib import Path
import runpy
import sys


def verify(file):
    records = [json.loads(line) for line in Path(file).read_text().splitlines()]
    adapter = runpy.run_path(str(Path(__file__).with_name("map_rows.py")))
    adapter["validate"](records)
    print(len(records), "trials", Counter(row["result"] for row in records))


if __name__ == "__main__":
    verify(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).with_name("results.jsonl"))
