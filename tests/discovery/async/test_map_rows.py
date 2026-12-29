"""Check the async discovery ledger without a client, database or network."""

import json
from pathlib import Path
import runpy
import unittest


here = Path(__file__).parent
adapter = runpy.run_path(str(here / "map_rows.py"))
records = [json.loads(line) for line in (here / "results.jsonl").read_text().splitlines()]


class DiscoveryTest(unittest.TestCase):
    def test_publication(self):
        rows = list(adapter["rows"](records))
        index = {row["id"].removeprefix("lookup-async-"): row for row in rows}
        self.assertEqual(len(rows), 644)
        self.assertEqual(len(index), len(rows))
        self.assertFalse(any("wrong-root" in key for key in index))
        self.assertNotIn("async-connect-args-service-user", index)
        self.assertEqual(index["async-connect-args-uri-service-user"]["result"], "fresh")
        self.assertEqual(index["pq-opendb-env-service-user"]["result"], "oldUser")
        self.assertEqual(index["pq-opendb-env-passfile"]["result"], "fresh")
        self.assertEqual(index["pgx-config-uri-cert"]["channel"], "func: pgx.ParseConfig()")
        self.assertEqual(index["pgx-config-uri-cert"]["call"], "pgx.ConnectConfig")
        self.assertEqual(index["pgx-register-uri-passfile"]["result"], "rejected")
        self.assertEqual(index["js-pool-node-ca-trust"]["result"], "untrusted")

    def test_mutated_evidence(self):
        for field, changes in (
            ("cert", {"serial": 101}),
            ("wrong-root", {"reason": "password authentication failed"}),
            ("service-user", {"user": "next_app"}),
            ("passfile", {"form": "unmeasured"}),
        ):
            snapshot = list(records)
            i = next(i for i, row in enumerate(records)
                     if row["field"] == field and row["mode"] == "pgx-pool" and row["form"] == "uri")
            snapshot[i] = dict(snapshot[i], **changes)
            with self.subTest(field=field), self.assertRaises(AssertionError):
                list(adapter["rows"](snapshot))

    def test_session_identity(self):
        snapshot = list(records)
        i = next(i for i, row in enumerate(records) if "second" in row)
        snapshot[i] = dict(snapshot[i], second=snapshot[i]["first"])
        self.assertEqual(adapter["signature"](snapshot[i]), adapter["signature"](records[i]))
        for changed in (snapshot, records[:-1], records + records[:1]):
            with self.assertRaises(AssertionError):
                list(adapter["rows"](changed))


if __name__ == "__main__":
    unittest.main()
