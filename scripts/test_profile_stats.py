from datetime import date
import unittest
from xml.etree import ElementTree
from profile_stats import DAY, LOGIN, languages, render, streaks, weeks

TODAY = date(2026, 1, 2)


def repo(name, sizes):
    edges = [dict(node=dict(name=k), size=v) for k, v in sizes.items()]
    return dict(name=name, stargazerCount=1, languages=dict(pageInfo=dict(hasNextPage=False), edges=edges))


class ProfileTests(unittest.TestCase):
    def test_streak(self):
        log = {TODAY-DAY*i: 1 for i in (1, 2, 4, 5, 6, 7)}
        self.assertEqual(streaks(log, TODAY), (2, 4))
        self.assertEqual(streaks(log, TODAY+DAY), (0, 4))
        log[TODAY] = 80
        self.assertEqual(streaks(log, TODAY), (3, 4))
        self.assertEqual(streaks({}, TODAY), (0, 0))

    def test_bins(self):
        self.assertEqual(weeks({TODAY: 3, TODAY-7*DAY: 4, TODAY-84*DAY: 1}, TODAY), [0]*10+[4,3])

    def test_languages(self):
        public = [repo(LOGIN, {'SVG': 999}), repo('a', {'PHP': 5, 'CSS': 2}), repo('b', {'PHP': 3})]
        self.assertEqual(languages(public), [('PHP', .8), ('CSS', .2)])
        self.assertEqual(languages([repo('a', dict.fromkeys('ABCDEFGH', 1))])[-1], ('Other', .375))

    def test_svg(self):
        for dark in (False, True):
            result = render({TODAY: 2}, [repo('a', {'A&B': 10})], TODAY, dark)
            ElementTree.fromstring(result)
            self.assertIn('prefers-reduced-motion', result)
