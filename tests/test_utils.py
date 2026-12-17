import unittest

from adsmanparse.utils import balance_parentheses


def is_balanced(s):
    depth = 0
    for c in s:
        depth += {"(": 1, ")": -1}.get(c, 0)
        if depth < 0:
            return False
    return depth == 0


class TestBalanceParentheses(unittest.TestCase):
    def check(self, raw, expected):
        result = balance_parentheses(raw)
        self.assertEqual(result, expected)
        self.assertTrue(is_balanced(result))

    def test_already_balanced_unchanged(self):
        for s in [
            "",
            "University of California, Berkeley",
            "Observatorio Astronomico Felix Aguilar (OAFA), San Juan, Argentina",
            "Dept. of Physics (Theory (Group A)), Univ. X",
        ]:
            self.assertEqual(balance_parentheses(s), s)

    def test_missing_close_at_end(self):
        self.check(
            "Observatorio Astronomico Felix Aguilar (OAFA",
            "Observatorio Astronomico Felix Aguilar (OAFA)",
        )

    def test_missing_close_before_delimiter(self):
        self.check(
            "Observatorio Astronomico Felix Aguilar (OAFA, San Juan, Argentina",
            "Observatorio Astronomico Felix Aguilar (OAFA), San Juan, Argentina",
        )
        self.check(
            "Felix Aguilar (OAFA ; San Juan",
            "Felix Aguilar (OAFA) ; San Juan",
        )

    def test_missing_close_skips_nested_delimiters(self):
        self.check(
            "Institute (Dept. (A, B) Theory, Univ. X",
            "Institute (Dept. (A, B) Theory), Univ. X",
        )

    def test_multiple_missing_close(self):
        self.check("Inst (A (B, Univ. X", "Inst (A (B)), Univ. X")

    def test_missing_open(self):
        self.check(
            "Observatorio Astronomico Felix Aguilar OAFA)",
            "(Observatorio Astronomico Felix Aguilar OAFA)",
        )
        self.check(
            "Felix Aguilar, OAFA), San Juan, Argentina",
            "Felix Aguilar, (OAFA), San Juan, Argentina",
        )

    def test_multiple_missing_open(self):
        self.check("Univ. X, A B), C)", "Univ. X, (A B), (C)")
        self.check("Univ. X, A B)), City", "Univ. X, ((A B)), City")

    def test_missing_open_skips_nested_delimiters(self):
        self.check(
            "Univ. X, Theory (A, B) Group), City",
            "Univ. X, (Theory (A, B) Group), City",
        )

    def test_both_missing(self):
        self.check(
            "Univ. X, OAFA), San Juan (Argentina",
            "Univ. X, (OAFA), San Juan (Argentina)",
        )

    def test_empty_stray_parens_removed(self):
        self.check("Univ. X (, San Juan", "Univ. X , San Juan")
        self.check("Univ. X, ), San Juan", "Univ. X, , San Juan")
        self.check("Univ. X (", "Univ. X ")


if __name__ == "__main__":
    unittest.main()
