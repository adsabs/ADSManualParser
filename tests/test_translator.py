import unittest

from adsmanparse.translator import Translator


class TestAuthorNames(unittest.TestCase):
    def test_embedded_suffix_follows_given_and_middle_names(self):
        name = {"surname": "Rodrigues Jr", "given_name": "Manoel", "middle_name": "T."}
        translator = Translator(data={"authors": [{"name": name}]})
        translator._get_auths_affils()
        self.assertEqual(translator.output["authors"], ["Rodrigues, Manoel T., Jr"])
        self.assertEqual(name["surname"], "Rodrigues Jr")

    def test_suffix_variants(self):
        for suffix in ("Jr", "Jr.", "Sr", "Sr.", "II", "III", "IV"):
            with self.subTest(suffix=suffix):
                name = {"surname": "de Silva, " + suffix, "given_name": "Ana"}
                self.assertEqual(
                    Translator()._get_name(name), ("de Silva, Ana, " + suffix, None)
                )

    def test_explicit_suffix_takes_precedence(self):
        name = {"surname": "Smith IV", "given_name": "Alex", "suffix": "Jr"}
        self.assertEqual(Translator()._get_name(name), ("Smith IV, Alex, Jr", None))

    def test_only_split_a_separate_trailing_token(self):
        for surname in ("Jr", "Ivanov", "Van IV Berg", "SmithIII", "Lee V"):
            with self.subTest(surname=surname):
                name = {"surname": surname, "given_name": "Sam"}
                self.assertEqual(Translator()._get_name(name), (surname + ", Sam", None))
