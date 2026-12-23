"""Unit tests for ArchiveOCRBench/register_stratum.py."""

import datetime as dt
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import register_stratum  # noqa: E402

SAMPLE_ENTRY = {
    "lon": -0.1278,
    "lat": 51.5074,
    "place": "London, United Kingdom",
    "precision": "provenance",
    "basis": "Publicly licensed correspondence held in London.",
    "region": "west_europe_americas",
    "era": "1750_1900",
    "period_detail": "1830s",
    "script": "Latin",
    "languages": "English",
    "kind": "Handwritten letters",
    "corpus": "extension",
    "note": "",
    "countries": ["GB"],
    "medium": "handwriting",
}


class RegisterStratumTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.tmp = Path(self.tmpdir.name)
        self.registry = self.tmp / "world_era_provenance.json"
        self.plan = self.tmp / "bench_coverage_plan.json"
        self.registry.write_text(
            json.dumps(
                {"schema_version": 2, "policy": "test", "strata": {"L1": SAMPLE_ENTRY}},
                indent=2,
                ensure_ascii=False,
            )
            + "\n",
            encoding="utf-8",
        )
        self.plan.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "stratum_assignments": {
                        "L1": {"tier": "1.a", "language_id": "en", "language_name": "English"}
                    },
                    "updated_date": "2026-01-01",
                },
                indent=2,
                ensure_ascii=False,
            )
            + "\n",
            encoding="utf-8",
        )

    def tearDown(self):
        self.tmpdir.cleanup()

    def _base_create_args(self, sid="L99"):
        return [
            "--id", sid,
            "--region", "mena",
            "--era", "1500_1750",
            "--period-detail", "1650s",
            "--medium", "print",
            "--script", "Arabic",
            "--languages", "Arabic",
            "--kind", "Printed treatise",
            "--countries", "EG,MA",
            "--lat", "30.0444",
            "--lon", "31.2357",
            "--place", "Cairo, Egypt",
            "--precision", "regional_anchor",
            "--basis", "Open-license archival edition from Cairo.",
            "--registry", str(self.registry),
            "--coverage-plan", str(self.plan),
            "--skip-validate",
        ]

    def _run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = register_stratum.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_create_new_stratum_with_geonames_and_coverage_plan(self):
        assignment = {"tier": "2", "language_id": "ar", "language_name": "Arabic"}
        argv = self._base_create_args("N199") + [
            "--geonames-id", "360630",
            "--note", "Test stratum",
            "--coverage-assignment", json.dumps(assignment),
        ]
        code, out, err = self._run_cli(argv)
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertEqual(payload["action"], "create")
        self.assertEqual(payload["id"], "N199")

        doc = json.loads(self.registry.read_text(encoding="utf-8"))
        self.assertIn("N199", doc["strata"])
        entry = doc["strata"]["N199"]
        self.assertEqual(entry["countries"], ["EG", "MA"])
        self.assertEqual(entry["geonames_id"], "360630")
        self.assertEqual(entry["corpus"], "extension")
        self.assertEqual(entry["note"], "Test stratum")

        plan_doc = json.loads(self.plan.read_text(encoding="utf-8"))
        self.assertEqual(plan_doc["stratum_assignments"]["N199"], assignment)
        self.assertEqual(plan_doc["updated_date"], dt.date.today().isoformat())

    def test_update_existing_preserves_untouched_fields(self):
        code, out, err = self._run_cli([
            "--id", "L1",
            "--update",
            "--period-detail", "1840s",
            "--countries", "GB,IE",
            "--registry", str(self.registry),
            "--skip-validate",
        ])
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["action"], "update")
        doc = json.loads(self.registry.read_text(encoding="utf-8"))
        entry = doc["strata"]["L1"]
        self.assertEqual(entry["period_detail"], "1840s")
        self.assertEqual(entry["countries"], ["GB", "IE"])
        self.assertEqual(entry["place"], SAMPLE_ENTRY["place"])
        self.assertEqual(entry["medium"], SAMPLE_ENTRY["medium"])

    def test_rejects_duplicate_create_and_missing_update(self):
        code, _, err = self._run_cli(self._base_create_args("L1"))
        self.assertEqual(code, 1)
        self.assertIn("already exists", err)

        code, _, err = self._run_cli([
            "--id", "L999",
            "--update",
            "--period-detail", "1900s",
            "--registry", str(self.registry),
            "--skip-validate",
        ])
        self.assertEqual(code, 1)
        self.assertIn("does not exist", err)

    def test_rejects_invalid_fields_and_private_text(self):
        bad_cases = [
            ("--countries", "usa"),
            ("--countries", "GB,"),
            ("--lat", "95"),
            ("--lat", "nan"),
            ("--lon", "181"),
            ("--lon", "inf"),
            ("--place", "Stanford, California"),
            ("--basis", "Added in W52.bench-test slice."),
            ("--coverage-assignment", "{bad json"),
            ("--coverage-assignment", json.dumps({"tier": "9", "language_id": "en", "language_name": "English"})),
            ("--coverage-assignment", json.dumps({"tier": "1.a", "language_id": "", "language_name": "English"})),
        ]
        for flag, value in bad_cases:
            with self.subTest(flag=flag, value=value):
                argv = list(self._base_create_args("L98"))
                if flag in argv:
                    idx = argv.index(flag)
                    argv[idx + 1] = value
                else:
                    argv.extend([flag, value])
                code, _, _ = self._run_cli(argv)
                self.assertEqual(code, 1)

    def test_dry_run_does_not_modify_files(self):
        before_reg = self.registry.read_bytes()
        before_plan = self.plan.read_bytes()
        argv = self._base_create_args("L77") + [
            "--dry-run",
            "--coverage-assignment",
            json.dumps({"tier": "3", "language_id": "xx", "language_name": "Test"}),
        ]
        code, out, err = self._run_cli(argv)
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["id"], "L77")
        self.assertEqual(self.registry.read_bytes(), before_reg)
        self.assertEqual(self.plan.read_bytes(), before_plan)

    def test_rolls_back_both_files_when_build_validate_fails(self):
        before_reg = self.registry.read_bytes()
        before_plan = self.plan.read_bytes()
        argv = [a for a in self._base_create_args("L88") if a != "--skip-validate"] + [
            "--coverage-assignment",
            json.dumps({"tier": "3", "language_id": "ar", "language_name": "Arabic"}),
        ]
        with mock.patch.object(
            register_stratum,
            "run_build_validate",
            side_effect=RuntimeError("simulated validation failure"),
        ):
            code, _, err = self._run_cli(argv)
        self.assertEqual(code, 1)
        self.assertIn("simulated validation failure", err)
        self.assertEqual(self.registry.read_bytes(), before_reg)
        self.assertEqual(self.plan.read_bytes(), before_plan)

    def test_rejects_invalid_enum_via_argparse(self):
        for flag, bad in (
            ("--region", "nowhere"),
            ("--era", "pre_1500"),
            ("--medium", "stone"),
            ("--corpus", "other"),
            ("--precision", "guess"),
        ):
            with self.subTest(flag=flag, bad=bad):
                argv = list(self._base_create_args("L97"))
                if flag in argv:
                    idx = argv.index(flag)
                    argv[idx + 1] = bad
                else:
                    argv.extend([flag, bad])
                with redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as ctx:
                        register_stratum.main(argv)
                self.assertEqual(ctx.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
