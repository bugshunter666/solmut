"""Tests for the mutator and the runner's file selection."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from solmut.mutate import _strip_non_code, apply_site, find_sites  # noqa: E402
from solmut.runner import Result, solidity_files  # noqa: E402

SOURCE = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

// a < b in a comment must not be a site
contract A {
    function f(uint256 a, uint256 b) public pure returns (bool) {
        require(a < b, "a < b");
        return a >= b && true;
    }
}
"""


class StripTests(unittest.TestCase):
    def test_comment_content_is_blanked_and_offsets_are_kept(self):
        stripped = _strip_non_code(SOURCE)
        self.assertEqual(len(stripped), len(SOURCE))
        self.assertEqual(stripped.count("\n"), SOURCE.count("\n"))
        self.assertNotIn("a < b in a comment", stripped)

    def test_string_content_is_blanked(self):
        stripped = _strip_non_code(SOURCE)
        self.assertNotIn('"a < b"', stripped)

    def test_code_survives(self):
        stripped = _strip_non_code(SOURCE)
        self.assertIn("require(a < b,", stripped)
        self.assertIn("a >= b && true", stripped)

    def test_an_unterminated_block_comment_does_not_crash(self):
        self.assertEqual(_strip_non_code("a /* b"), "a     ")

    def test_an_escaped_quote_does_not_end_a_string(self):
        stripped = _strip_non_code('f("a\\"b < c"); x < y')
        self.assertIn("x < y", stripped)
        self.assertNotIn("b < c", stripped)


class SiteTests(unittest.TestCase):
    def test_only_code_sites_are_found(self):
        labels = [s.label for s in find_sites("A.sol", SOURCE)]
        self.assertEqual(labels, ["lt->le", "ge->gt", "and->or", "true->false"])

    def test_a_site_carries_its_line_and_column(self):
        site = find_sites("A.sol", SOURCE)[0]
        self.assertEqual((site.line, site.column), (7, 18))

    def test_apply_site_changes_only_that_site(self):
        site = find_sites("A.sol", SOURCE)[0]
        mutated = apply_site(SOURCE, site)
        self.assertIn("require(a <= b,", mutated)
        self.assertIn("a >= b && true", mutated)
        self.assertEqual(mutated.count("\n"), SOURCE.count("\n"))

    def test_apply_site_refuses_a_site_that_no_longer_fits(self):
        site = find_sites("A.sol", SOURCE)[0]
        self.assertIsNone(apply_site("contract B {}", site))

    def test_operators_are_not_mutated_into_each_other(self):
        src = "contract A { function f(uint a, uint b) public pure returns (bool) { return a <= b; } }"
        labels = [s.label for s in find_sites("A.sol", src)]
        self.assertEqual(labels, ["le->lt"])
        mutated = apply_site(src, find_sites("A.sol", src)[0])
        self.assertIn("a < b", mutated)
        self.assertNotIn("a <=< b", mutated)


class FileSelection(unittest.TestCase):
    def test_vendored_and_build_directories_are_skipped(self):
        root = Path(tempfile.mkdtemp(prefix="solmut-test-"))
        for relative in ("src/A.sol", "lib/forge-std/B.sol", "out/C.sol", "cache/D.sol", "script/E.sol"):
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("contract X {}")
        try:
            names = [p.relative_to(root).as_posix() for p in solidity_files(root)]
            self.assertEqual(names, ["script/E.sol", "src/A.sol"])
        finally:
            import shutil
            shutil.rmtree(root, ignore_errors=True)


class ResultTests(unittest.TestCase):
    def test_score_counts_kills_over_measured_mutants(self):
        result = Result(killed=3, survived=1)
        self.assertEqual(result.score, 75.0)

    def test_unbuildable_mutants_do_not_enter_the_score(self):
        result = Result(killed=0, survived=0, skipped=5)
        self.assertEqual(result.score, 0.0)
        self.assertEqual(result.as_dict()["skipped_unbuildable"], 5)


if __name__ == "__main__":
    unittest.main()
