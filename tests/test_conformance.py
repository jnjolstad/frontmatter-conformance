"""Conformance checks: flat parser vs. vectors/*.json, with PyYAML as the oracle."""

import json
import pathlib
import unittest

import yaml

from flat_parser import FlatSubsetError, parse

ROOT = pathlib.Path(__file__).resolve().parent.parent
VECTOR_DIR = ROOT / "vectors"
REQUIRED = {"id", "description", "frontmatter", "verdict", "pyyaml_verdict",
            "oracle_policy", "divergence"}


def load_vectors():
    out = []
    for path in sorted(VECTOR_DIR.glob("*.json")):
        vec = json.loads(path.read_text(encoding="utf-8"))
        vec["_file"] = path.name
        out.append(vec)
    return out


def run_flat(text):
    try:
        return "accept", parse(text)
    except FlatSubsetError:
        return "reject", None


def run_oracle(text):
    try:
        return "accept", yaml.safe_load(text)
    except yaml.YAMLError:
        return "reject", None


class VectorShapeTests(unittest.TestCase):
    def test_vectors_are_well_formed(self):
        vecs = load_vectors()
        self.assertGreaterEqual(len(vecs), 50)
        ids = [v.get("id") for v in vecs]
        self.assertEqual(len(ids), len(set(ids)), "duplicate vector ids")
        for v in vecs:
            with self.subTest(vector=v["_file"]):
                self.assertFalse(REQUIRED - v.keys())
                self.assertEqual(v["_file"], v["id"] + ".json")
                self.assertIn(v["verdict"], {"accept", "reject"})
                self.assertIn(v["pyyaml_verdict"], {"accept", "reject"})
                if v["verdict"] == "accept":
                    self.assertIn("expected", v)
                else:
                    self.assertNotIn("expected", v)
                self.assertIn(v["oracle_policy"], {"agree", "divergent"})
                self.assertIn(v["divergence"],
                              {"none", "flat_stricter", "value_differs"})
                self.assertEqual(v["oracle_policy"] == "agree",
                                 v["divergence"] == "none")


class ConformanceTests(unittest.TestCase):
    def test_flat_parser_matches_expected(self):
        for v in load_vectors():
            with self.subTest(vector=v["id"]):
                verdict, value = run_flat(v["frontmatter"])
                self.assertEqual(verdict, v["verdict"])
                if verdict == "accept":
                    self.assertEqual(value, v["expected"])

    def test_oracle_matches_recorded_pyyaml_output(self):
        for v in load_vectors():
            with self.subTest(vector=v["id"]):
                verdict, value = run_oracle(v["frontmatter"])
                self.assertEqual(verdict, v["pyyaml_verdict"])
                if verdict == "accept":
                    self.assertEqual(value, v["pyyaml_expected"])

    def test_divergence_labels_match_actual_outcomes(self):
        for v in load_vectors():
            with self.subTest(vector=v["id"]):
                fv, fval = run_flat(v["frontmatter"])
                ov, oval = run_oracle(v["frontmatter"])
                if fv == "accept" and ov == "reject":
                    kind = "flat_looser"
                elif fv == "reject" and ov == "accept":
                    kind = "flat_stricter"
                elif fv == "accept" and ov == "accept" and fval != oval:
                    kind = "value_differs"
                else:
                    kind = "none"
                # Flat subset must never accept something full YAML rejects.
                self.assertNotEqual(kind, "flat_looser")
                self.assertEqual(kind, v["divergence"])


if __name__ == "__main__":
    unittest.main()
