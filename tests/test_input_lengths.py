"""Regression checks for first-login measurements published on driver pages."""

import unittest

from input_lengths import check, coverage, nested


class LengthTests(unittest.TestCase):
    def test_distinct_replay_ids(self):
        ids = [
            item["id"]
            for part in ("driver", "managed", "bindings", "hooks", "odbc", "nested")
            for item in check.catalog(part)
        ]
        self.assertEqual(len(ids), len(set(ids)))

    def test_service_selected_passfile_does_not_cover_service_password(self):
        clients = {"odbc": {"driver": "psqlODBC"}}
        groups = {"odbc": ["C", "unixODBC"]}
        row = {
            "placement": "matrix",
            "group": "odbc",
            "connection": "direct",
            "method": "password",
            "credential": "service file",
        }
        samples = [
            {**row, "id": "size-odbc-direct-nested"},
            {**row, "id": "size-odbc-pooled-service", "connection": "pooled"},
        ]
        with self.assertRaisesRegex(ValueError, "psqlODBC"):
            coverage.verify([row], samples, groups, clients)
        samples.append({**row, "id": "size-odbc-direct-service"})
        coverage.verify([row], samples, groups, clients)

    def test_adjacent_failure_must_be_reproducible(self):
        case = next(i for i in check.catalog("odbc") if i["form"] == "dsn")
        for result in (
            {"990": "accepted", "992": "authentication"},
            {"990": "accepted", "991": "timeout"},
            {"990": "accepted", "991": "line-too-long"},
        ):
            with self.assertRaises((KeyError, AssertionError)):
                check.validate([case], {case["id"]: result})

    def test_crash_is_not_a_login_rejection(self):
        case = next(
            i for i in check.catalog("driver") if i["id"] == "size-r-direct-service"
        )
        samples = {"128": "accepted", "1012": "accepted", "1013": "authentication"}
        with self.assertRaises(AssertionError):
            check.validate([case], {case["id"]: samples})

    def test_pgx_readers_have_different_overhead(self):
        case = next(i for i in check.catalog("nested") if i["case"]["group"] == "pgx")
        with self.assertRaises((KeyError, AssertionError)):
            nested.validate(
                [case], {case["id"]: {"65526": "accepted", "65527": "line-too-long"}}
            )


if __name__ == "__main__":
    unittest.main()
