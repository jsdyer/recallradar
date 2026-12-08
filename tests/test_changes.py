import unittest
from scripts.notice_history import compare


class Changes(unittest.TestCase):
    def test_separate(self):
        s = {}

        def run(t, title, product):
            return compare(
                s,
                dict(
                    retrievedAt=t,
                    rows=[
                        dict(
                            id="7",
                            url="https://recalls-rappels.canada.ca/en/x",
                            title=title,
                            product=product,
                            issue="",
                            category="",
                            archived=False,
                            updated=t,
                        )
                    ],
                ),
            )

        self.assertFalse(run("1", "Expanded foam", "a")["mentions"])
        self.assertFalse(run("2", "Expanded foam", "a")["changes"])
        v = run("3", "Expanded recall", "a and b")
        self.assertEqual(v["changes"][0]["fields"]["product"], ["a", "a and b"])
        self.assertEqual(v["changes"][0]["before"], "2")
        self.assertEqual(len(v["mentions"]), 1)

class Monthly(unittest.TestCase):
    def test_due(self):
        from datetime import date
        from scripts.refresh_vehicle_history import due
        self.assertFalse(due("2026-12-10", date(2027,1,4)))
        self.assertTrue(due("2026-12-10", date(2027,1,5)))
        self.assertFalse(due("2027-01-05", date(2027,1,31)))
