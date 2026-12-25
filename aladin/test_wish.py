import unittest

from wish import grant


class GrantTest(unittest.TestCase):
    def test_capitalises(self):
        self.assertEqual(grant("a  faster laptop"), "Granted: A faster laptop.")

    def test_empty_wish(self):
        self.assertEqual(grant("   "), "Your wish is my command. What is it?")


if __name__ == "__main__":
    unittest.main()
