import unittest

from op_return import decode_op_return, matching_terms


class DecodeTests(unittest.TestCase):
    def test_empty_and_multiple_pushes(self):
        self.assertEqual(decode_op_return("6a"), b"")
        self.assertEqual(decode_op_return("6A0001414c01424d0100434e0100000044"), b"ABCD")
        self.assertEqual(decode_op_return("6a4f515560"), b"\x81\x01\x05\x10")

    def test_push_boundaries(self):
        for size, prefix in (
            (75, "4b"), (76, "4c4c"), (255, "4cff"), (256, "4d0001"),
            (65535, "4dffff"), (65536, "4e00000100"),
        ):
            with self.subTest(size=size):
                data = b"x" * size
                script = "6a" + prefix + data.hex()
                self.assertEqual(decode_op_return(script), data)
                self.assertIsNone(decode_op_return(script[:-2]))

    def test_invalid_input_and_non_pushes(self):
        for script in (None, 42, b"6a", [], "", "00", "6a0", "6azz", "6aéé",
                       "6a  00", "6a50", "6a61", "6a01416a", "6a014176"):
            with self.subTest(script=script):
                self.assertIsNone(decode_op_return(script))

    def test_truncated_lengths_and_data(self):
        for suffix in ("02ff", "4c", "4d", "4d00", "4e000000", "4effffffff"):
            with self.subTest(suffix=suffix):
                self.assertIsNone(decode_op_return("6a0141" + suffix))


class MatchTests(unittest.TestCase):
    def test_casefold_order_deduplication_and_literal_metacharacters(self):
        terms = ("", ".[", "STRASSE", "strasse", ".*", "é")
        self.assertEqual(matching_terms("Straße É .[".encode(), terms), [".[", "STRASSE", "é"])

    def test_invalid_utf8_and_empty_data(self):
        self.assertEqual(matching_terms(b"ok\xff", ("ok",)), [])
        self.assertEqual(matching_terms(b"", ("", "ok")), [])


if __name__ == "__main__":
    unittest.main()
