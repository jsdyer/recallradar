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
