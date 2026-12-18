import copy
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / ".github" / "scripts" / "update_demo_catalog.py"
SPEC = importlib.util.spec_from_file_location("update_demo_catalog", SCRIPT)
catalog = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(catalog)


class ApprovedSubmissionTests(unittest.TestCase):
    def setUp(self):
        self.demos = [{
            "id": "stable-original-id", "name": "Original demo", "description": "Original description",
            "solutionArea": "Data & AI", "repositoryUrl": "https://github.com/example/original",
            "videoUrl": "", "tags": ["Fabric"], "owner": "Community", "extra": "preserved",
        }, {
            "id": "another-demo", "name": "Another demo", "description": "Another description",
            "solutionArea": "Azure", "repositoryUrl": "https://github.com/example/another",
            "videoUrl": "", "tags": ["Azure"], "owner": "Community",
        }]
        self.fields = {
            "Submission Type": "New project", "Original Demo ID": "_No response_",
            "Demo Name": "New demo", "Description": "A useful new demo.\n\nWith another paragraph.",
            "GitHub Repository": "https://github.com/example/new-demo", "Demo Video": "_No response_",
            "Solution Area": "Data & AI", "Tags": "Fabric, Copilot", "Demo Owner": "Community",
        }

    def body(self, **changes):
        fields = {**self.fields, **changes}
        return "\n\n".join(f"### {label}\n\n{value}" for label, value in fields.items())

    def test_new_and_legacy_submissions_append(self):
        for legacy in (False, True):
            with self.subTest(legacy=legacy):
                body = self.body()
                if legacy:
                    body = body[body.index("### Demo Name"):]
                result, operation = catalog.apply_submission(self.demos, body)
                self.assertEqual(operation, "added")
                self.assertEqual(len(result), 3)
                self.assertEqual(result[-1]["id"], "new-demo")
                self.assertEqual(result[-1]["videoUrl"], "")
                self.assertEqual(result[-1]["tags"], ["Fabric", "Copilot"])
                self.assertIn("\n\nWith another paragraph.", result[-1]["description"])
                self.assertEqual(len(self.demos), 2)

    def test_update_preserves_id_position_extra_fields_and_other_entries(self):
        before = copy.deepcopy(self.demos)
        result, operation = catalog.apply_submission(self.demos, self.body(**{
            "Submission Type": "Update existing project", "Original Demo ID": "stable-original-id",
            "Demo Name": "Renamed demo", "GitHub Repository": "https://github.com/example/renamed",
        }))
        self.assertEqual(operation, "updated")
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["id"], "stable-original-id")
        self.assertEqual(result[0]["name"], "Renamed demo")
        self.assertEqual(result[0]["repositoryUrl"], "https://github.com/example/renamed")
        self.assertEqual(result[0]["extra"], "preserved")
        self.assertEqual(result[1], before[1])
        self.assertEqual(self.demos, before)

    def test_update_does_not_conflict_with_itself(self):
        result, _ = catalog.apply_submission(self.demos, self.body(**{
            "Submission Type": "Update existing project", "Original Demo ID": "stable-original-id",
            "Demo Name": "Original demo", "GitHub Repository": "https://github.com/EXAMPLE/original.git/",
        }))
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["id"], "stable-original-id")

    def test_missing_unknown_or_ambiguous_edit_targets_are_rejected(self):
        for target in ("_No response_", "does-not-exist"):
            with self.subTest(target=target), self.assertRaises(ValueError):
                catalog.apply_submission(self.demos, self.body(**{
                    "Submission Type": "Update existing project", "Original Demo ID": target,
                }))
        with self.assertRaisesRegex(ValueError, "exactly one"):
            catalog.apply_submission(self.demos + [self.demos[0]], self.body(**{
                "Submission Type": "Update existing project", "Original Demo ID": "stable-original-id",
            }))

    def test_duplicate_checks_exclude_only_the_edit_target(self):
        for updating in (False, True):
            for collision in (
                {"Demo Name": "Another demo"},
                {"GitHub Repository": "https://github.com/EXAMPLE/another.git/"},
            ):
                fields = dict(collision)
                if updating:
                    fields.update({"Submission Type": "Update existing project", "Original Demo ID": "stable-original-id"})
                with self.subTest(updating=updating, collision=collision), self.assertRaises(ValueError):
                    catalog.apply_submission(self.demos, self.body(**fields))

    def test_invalid_operation_and_target_combinations_are_rejected(self):
        for changes in (
            {"Submission Type": "Delete project"},
            {"Original Demo ID": "stable-original-id"},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                catalog.apply_submission(self.demos, self.body(**changes))

    def test_invalid_submission_fields_are_rejected(self):
        for changes in (
            {"Demo Name": ""}, {"Description": ""}, {"Tags": ", ,"},
            {"Demo Owner": "A\nB"}, {"Solution Area": "Unsupported"},
            {"GitHub Repository": "https://github.com/example/demo/tree/main"},
            {"GitHub Repository": "https://github.com@evil.example/example/demo"},
            {"Demo Video": "javascript:alert(1)"}, {"Tags": "x" * 31},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                catalog.apply_submission(self.demos, self.body(**changes))

    def test_repeated_or_unexpected_headings_are_rejected(self):
        for suffix in ("\n\n### Demo Name\n\nInjected", "\n\n### Extra section\n\nText"):
            with self.subTest(suffix=suffix), self.assertRaises(ValueError):
                catalog.apply_submission(self.demos, self.body() + suffix)

    def test_cli_writes_an_update_but_leaves_the_catalog_unchanged_on_invalid_target(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "demos.json"
            path.write_text(json.dumps(self.demos), encoding="utf-8")
            fields = {
                "Submission Type": "Update existing project", "Original Demo ID": "stable-original-id",
                "Demo Name": "Renamed from a proposal",
            }
            environment = {**os.environ, "ISSUE_BODY": self.body(**fields)}
            result = subprocess.run(
                [sys.executable, "-B", str(SCRIPT), str(path)],
                env=environment, capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(len(saved), 2)
            self.assertEqual(saved[0]["id"], "stable-original-id")
            self.assertEqual(saved[0]["name"], "Renamed from a proposal")
            before = path.read_bytes()
            environment["ISSUE_BODY"] = self.body(**{**fields, "Original Demo ID": "missing-target"})
            result = subprocess.run(
                [sys.executable, "-B", str(SCRIPT), str(path)],
                env=environment, capture_output=True, text=True, check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("exactly one existing project", result.stderr)
            self.assertEqual(path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
