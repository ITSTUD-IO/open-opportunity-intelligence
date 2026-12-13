"""Behavioral guarantees for company-size bias and premature saturation."""
import copy
import unittest

from packages.signals.opportunity import aggregate, WEIGHTS


def job(id, title, text=''):
    return {'id': str(id), 'source': 'greenhouse', 'board': 'test',
            'title': title, 'url': 'https://example.org/' + str(id),
            'raw': {'content': text}}


def score(jobs, **kwargs):
    return aggregate(jobs, **kwargs)[0]


class ScoringNormalizationTests(unittest.TestCase):
    def test_scaling_the_same_role_mix_does_not_favor_the_larger_board(self):
        template = [job(0, 'Cloud Engineer'), job(1, 'Cloud Engineer'),
                    job(2, 'DevOps Engineer'), job(3, 'Engineer', 'Build AWS services.'),
                    *[job(i, 'Accountant') for i in range(4, 10)]]
        larger = []
        for i in range(20):
            for posting in template:
                clone = copy.deepcopy(posting)
                clone['id'] = f'{i}:{posting["id"]}'
                clone['url'] = 'https://example.org/' + clone['id']
                larger.append(clone)
        small, big = score(template), score(larger)
        self.assertEqual(small['score'], big['score'])
        self.assertEqual(small['raw_score'], big['raw_score'])
        self.assertEqual(big['roles_analyzed'], small['roles_analyzed'] * 20)
        self.assertEqual(big['roles_with_signals'], small['roles_with_signals'] * 20)

    def test_repeated_single_category_does_not_earn_a_volume_bonus(self):
        self.assertEqual(score([job(0, 'Cloud Engineer')])['score'],
                         score([job(i, 'Cloud Engineer') for i in range(100)])['score'])

    def test_more_unrelated_roles_never_increase_priority(self):
        focused = score([job(0, 'Cloud Engineer')])
        diluted = score([job(0, 'Cloud Engineer'), *[job(i, 'Accountant') for i in range(1, 10)]])
        self.assertLess(diluted['score'], focused['score'])
        self.assertEqual(diluted['roles_with_signals'], 1)

    def test_even_all_six_description_categories_do_not_saturate_a_single_role(self):
        p = score([job(0, 'Engineer', 'Build an internal developer platform with AWS, Terraform, architecture, LLM and legacy migration.')])
        self.assertEqual(len(p['category_counts']), 6)
        self.assertEqual(p['score'], 50)
        self.assertEqual(p['sample_support'], 'single_role')

    def test_title_supported_evidence_is_stronger_than_description_only(self):
        title = score([job(0, 'Cloud Engineer')])
        description = score([job(0, 'Engineer', 'Build AWS services.')])
        self.assertGreater(title['score'], description['score'])
        self.assertAlmostEqual(title['raw_score'], 2 * description['raw_score'], places=5)

    def test_location_duplicates_and_repeated_keywords_do_not_increase_score(self):
        a = job(0, 'Cloud Engineer', 'AWS AWS Azure cloud.')
        a['raw']['internal_job_id'] = 42
        b = copy.deepcopy(a)
        b.update(id='b', url='https://example.org/b', location='Vienna')
        self.assertEqual(score([a])['score'], score([a, b])['score'])

    def test_zero_weight_categories_cannot_contribute_through_density(self):
        weights = dict(WEIGHTS, cloud=0)
        self.assertEqual(score([job(0, 'Cloud Engineer')], weights=weights)['score'], 0)
        self.assertEqual(score([job(0, 'Cloud Engineer')], weights={c: 0 for c in WEIGHTS})['score'], 0)

    def test_weights_are_relative_and_components_reconcile(self):
        jobs = [job(0, 'Cloud Engineer'), job(1, 'DevOps Engineer')]
        weights = {c: 1 for c in WEIGHTS}
        p = score(jobs, weights=weights)
        q = score(jobs, weights={c: 2 for c in WEIGHTS})
        self.assertEqual(p['score'], q['score'])
        self.assertAlmostEqual(sum(c['points'] for c in p['contributions']), p['raw_score'], places=5)
        self.assertAlmostEqual(sum(p['score_components'].values()), p['raw_score'], places=5)

    def test_scores_are_naturally_bounded_without_clipping(self):
        for size in (1, 2, 20):
            p = score([job(i, 'Cloud DevOps Platform Engineering Architecture LLM Legacy Migration Engineer') for i in range(size)])
            self.assertLessEqual(p['raw_score'], 100)
            self.assertGreaterEqual(p['raw_score'], 0)
            self.assertEqual(p['score'], round(p['raw_score'], 2))
