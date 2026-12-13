import unittest
from packages.signals.opportunity import aggregate
from packages.signals.rules import summarize


def job(id, title, content, requisition=42, source='greenhouse', board='test', location='Berlin'):
    return {'id': id, 'title': title, 'source': source, 'board': board,
            'url': 'https://example.org/' + id, 'location': location,
            'raw': {'content': content, 'internal_job_id': requisition}}


class RoleDeduplicationTests(unittest.TestCase):
    def test_one_role_combines_locations_and_different_category_evidence(self):
        jobs = [job('a', 'Cloud Engineer', 'AWS', location='Berlin'),
                job('b', 'DevOps Engineer', 'Terraform', location='Vienna')]
        p = aggregate(jobs)[0]
        self.assertEqual(p['roles_analyzed'], 1)
        self.assertEqual(p['roles_with_signals'], 1)
        self.assertEqual(p['postings_with_signals'], 2)
        self.assertEqual(p['score'], 46.43)  # one role, two title-supported categories
        self.assertEqual(p['category_counts'], {'cloud': 1, 'devops': 1})
        for evidence in p['evidence'].values():
            self.assertEqual(evidence[0]['role_locations'], ['Berlin', 'Vienna'])
            self.assertEqual(evidence[0]['role_posting_ids'], ['a', 'b'])
        self.assertEqual(aggregate(jobs), aggregate(jobs[::-1]))
        summary = summarize(jobs)[0]
        self.assertEqual(summary['roles_with_signals'], 1)
        self.assertEqual(summary['postings_with_signals'], 2)

    def test_both_original_evidence_urls_survive_without_inflating_count(self):
        p = aggregate([job('a', 'Cloud Engineer', 'AWS'), job('b', 'Cloud Engineer', 'Azure')])[0]
        self.assertEqual(p['score'], 35.71)
        self.assertEqual(p['category_counts']['cloud'], 1)
        self.assertEqual(p['posting_category_counts']['cloud'], 2)
        self.assertEqual({e['url'] for e in p['evidence']['cloud']}, {'https://example.org/a', 'https://example.org/b'})

    def test_nonmatching_location_posting_is_retained_in_role_evidence(self):
        p = aggregate([job('a', 'Cloud Engineer', 'AWS'), job('b', 'Engineer', 'General engineering', location='Vienna')])[0]
        e = p['evidence']['cloud'][0]
        self.assertEqual({j['url'] for j in e['role_postings']}, {'https://example.org/a', 'https://example.org/b'})
        self.assertEqual(e['role_locations'], ['Berlin', 'Vienna'])

    def test_same_title_or_missing_requisition_is_not_a_dedup_key(self):
        for req in (None, '', False, 0, 'not-a-requisition'):
            p = aggregate([job('a', 'Cloud Engineer', 'AWS', req), job('b', 'Cloud Engineer', 'AWS', req)])[0]
            self.assertEqual(p['roles_analyzed'], 2)
        p = aggregate([job('a', 'Cloud Engineer', 'AWS', 1), job('b', 'Cloud Engineer', 'AWS', 2)])[0]
        self.assertEqual(p['roles_analyzed'], 2)

    def test_numeric_id_representation_and_duplicate_order_are_stable(self):
        a = job('a', 'Cloud Engineer', 'AWS', '042')
        b = job('b', 'DevOps Engineer', 'Terraform', 42)
        self.assertEqual(aggregate([a, b])[0]['roles_analyzed'], 1)
        conflict = {**a, 'title': 'DevOps Engineer', 'raw': {'content': 'Terraform'}}
        self.assertEqual(aggregate([a, conflict]), aggregate([conflict, a]))

    def test_requisitions_are_source_and_board_scoped(self):
        profiles = aggregate([job('a', 'Cloud Engineer', 'AWS'), job('b', 'Cloud Engineer', 'AWS', board='other')])
        self.assertEqual(len(profiles), 2)
        self.assertTrue(all(p['roles_analyzed'] == 1 for p in profiles))
        p = aggregate([job('a', 'Cloud Engineer', 'AWS', source='ashby'), job('b', 'Cloud Engineer', 'AWS', source='ashby')])[0]
        self.assertEqual(p['roles_analyzed'], 2)
