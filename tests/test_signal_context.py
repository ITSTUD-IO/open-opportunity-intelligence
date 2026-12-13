"""Synthetic regression cases motivated by the DACH review; no live data."""
import unittest
from packages.signals.rules import detect


def posting(title, content):
    return {'id': '1', 'source': 'greenhouse', 'board': 'test', 'title': title,
            'url': 'https://example.org/1', 'raw': {'content': content}}


class ContextTests(unittest.TestCase):
    def categories(self, title, text):
        return {s['category'] for s in detect(posting(title, text))}

    def test_links_do_not_create_keywords_but_anchor_labels_survive(self):
        for value in ('app.example.cloud/register', 'https://example.org/cloud',
                      'www.example.ai/llm', 'hello@example.cloud',
                      '<a href="https://example.cloud">app.example.cloud</a>'):
            with self.subTest(value=value):
                self.assertEqual(self.categories('Accountant', value), set())
        self.assertEqual(self.categories('Engineer', '<a href="https://example.org">AWS</a>'), {'cloud'})

    def test_encoded_html_is_parsed_before_context_filtering(self):
        text = '&lt;h2&gt;About us&lt;/h2&gt;&lt;p&gt;Cloud architecture.&lt;/p&gt;&lt;h2&gt;Your mission&lt;/h2&gt;&lt;p&gt;Build Terraform tooling.&lt;/p&gt;'
        self.assertEqual(self.categories('Engineer', text), {'devops'})

    def test_company_and_benefits_excluded_while_requirements_remain(self):
        text = '<h2>About us</h2><p>We sell cloud architecture.</p><h2>Requirements</h2><p>Operate Kubernetes.</p><h2>Benefits</h2><p>LLM learning budget.</p>'
        self.assertEqual(self.categories('Engineer', text), {'cloud'})

    def test_plain_text_sections_and_unknown_description_survive(self):
        self.assertEqual(self.categories('Engineer', 'About us\nCloud architecture.\nYour mission\nImplement Terraform.'), {'devops'})
        self.assertEqual(self.categories('Engineer', 'Implement AWS and Terraform.'), {'cloud', 'devops'})

    def test_sales_audiences_are_not_internal_investment(self):
        text = '<h2>Your impact</h2><p>Partner with cloud hyperscalers AWS and Azure.</p><p>Engage technical buyers in DevOps and platform engineering.</p>'
        self.assertEqual(self.categories('Account Executive', text), set())
        self.assertEqual(self.categories('GTM Engineer', 'Write messages to technical buyers such as DevOps and platform engineers.'), set())

    def test_implementation_survives_in_commercial_and_customer_roles(self):
        self.assertEqual(self.categories('Sales Operations Manager', 'Build AWS ingestion services for our internal tooling.'), {'cloud'})
        self.assertEqual(self.categories('Solutions Engineer', 'Build customer integrations using Kubernetes and Terraform.'), {'cloud', 'devops'})

    def test_architecture_nouns_do_not_count_as_implementation_verbs(self):
        self.assertEqual(self.categories('Technical Recruiter', 'Hire enterprise architects for architecture teams.'), set())
        self.assertEqual(self.categories('Account Executive', 'Experience with cloud architecture.'), set())

    def test_context_is_attached_to_the_actual_accepted_match(self):
        signals = detect(posting('Engineer', '<h2>Your mission</h2><p>Build Terraform tooling.</p>'))
        match = signals[0]['matched_terms'][0]
        self.assertEqual(match['section'], 'Your mission')
        self.assertEqual(match['context'], 'Build Terraform tooling.')
        self.assertEqual(match['term'], 'Terraform')

    def test_rejected_occurrence_does_not_hide_later_role_evidence(self):
        self.assertEqual(self.categories('Engineer', 'Sell to cloud customers. Build AWS services.'), {'cloud'})
