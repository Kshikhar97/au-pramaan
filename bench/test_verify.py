"""Seven required fixture gates plus adversarial section and provenance checks."""
import unittest
from pramaan.verify import Evidence,Claim,verify


def source(text,section='Debit Cards'):
    """Build obviously synthetic provenance around the requested acceptance values."""
    return Evidence(text,'https://test.invalid/TEST_DOCUMENT',section)


class SevenAcceptanceTests(unittest.TestCase):
    """The user's seven Phase 1 verification gates, with no retrieval dependencies."""
    def test_1_unsupported_500(self):
        self.assertFalse(verify('Rs 500',[source('Replacement fee Rs 200')]).passed)
    def test_2_debit_200(self):
        self.assertTrue(verify('debit card replacement is Rs 200',[source('Replacement fee Rs 200')]).passed)
    def test_3_credit_wrong_section(self):
        self.assertFalse(verify('credit card replacement is Rs 200',[source('Replacement fee Rs 200')]).passed)
    def test_4_currency_normalization(self):
        self.assertTrue(verify('Rs.1399',[source('Rs 1,399')]).passed)
    def test_5_unsupported_timeline(self):
        self.assertFalse(verify('takes 3-5 working days',[source('Replacement fee Rs 200')]).passed)
    def test_6_honest_uncertainty(self):
        self.assertTrue(verify('I cannot confirm the current fee',[]).passed)
    def test_7_question_echo(self):
        self.assertTrue(verify('I have Rs 5 lakh',[],question='I have Rs 5 lakh').passed)


class AdversarialTests(unittest.TestCase):
    """Numeric overlap, negations and section leakage must not become support."""
    def test_question_amount_not_fee_permission(self):
        self.assertFalse(verify('debit card replacement is Rs 500',[],question='I have Rs 500').passed)
    def test_number_boundaries(self):
        self.assertFalse(verify('Rs 200',[source('Rs 2000')]).passed)
    def test_negated_eligibility(self):
        self.assertFalse(verify('TEST_PRODUCT holders are eligible',[source('TEST_PRODUCT holders are not eligible')]).passed)
    def test_changed_timeline(self):
        self.assertFalse(verify('within 24 hours',[source('within 48 hours')]).passed)
    def test_product_and_document_name(self):
        self.assertFalse(verify('TEST_OTHER',[source('TEST_PRODUCT')]).passed)
        self.assertFalse(verify('TEST_OTHER_DOCUMENT',[source('TEST_DOCUMENT')]).passed)
    def test_cited_section_is_binding(self):
        self.assertFalse(verify([Claim('Rs 200','https://test.invalid/TEST_DOCUMENT','Credit Cards')],[source('Rs 200')]).passed)
    def test_value_must_be_adjacent_to_charge_label(self):
        self.assertFalse(verify('debit card replacement is Rs 200',[source('Annual fee Rs 200; replacement fee Rs 300')]).passed)
    def test_fee_conditions_cannot_be_dropped(self):
        self.assertFalse(verify('debit card replacement is Rs 200',[source('Replacement fee Rs 200 only for TEST_PRODUCT')]).passed)
    def test_exact_cited_quote_with_unknown_section(self):
        evidence=source('Debit card replacement fee Rs 200',section=None)
        self.assertTrue(verify([Claim(evidence.text,evidence.url,None)],[evidence]).passed)
    def test_percent_is_not_currency(self):
        self.assertFalse(verify('Rs 200',[source('200%')]).passed)
    def test_negative_is_not_positive(self):
        self.assertFalse(verify('Rs 200',[source('Rs -200')]).passed)


if __name__=='__main__': unittest.main(verbosity=2)
