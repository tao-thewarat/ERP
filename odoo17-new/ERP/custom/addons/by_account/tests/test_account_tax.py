from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError

class TestAccountTax(TransactionCase):

    def setUp(self):
        super(TestAccountTax, self).setUp()
        # Arrange: Create a new account.tax record with initial values
        self.tax = self.env['account.tax'].create({
            'name': 'Test Tax',
            'amount': 0.0,
            'type_tax_use': 'sale',
            'amount_type': 'percent',
            'allocation_of_input_tax': True,
            'claim': 50.0,
        })

    def test_compute_non_claim(self):
        # Act: Trigger the _compute_non_claim method indirectly by writing the 'claim' field
        self.tax.write({'claim': 70.0})
        
        # Assert: Check if the non_claim field is computed correctly
        self.assertEqual(self.tax.non_claim, 30.0, "The non_claim should be 30 when claim is 70.")

    def test_onchange_allocation_of_input_tax_true(self):
        # Arrange
        self.tax.allocation_of_input_tax = True
        
        # Act
        self.tax._onchange_allocation_of_input_tax()

        # Assert
        self.assertEqual(self.tax.claim, 50, "Claim should be set to 50 when allocation_of_input_tax is True.")
        self.assertEqual(self.tax.non_claim, 50, "Non-Claim should be set to 50 when allocation_of_input_tax is True.")

    def test_onchange_allocation_of_input_tax_false(self):
        # Arrange
        self.tax.allocation_of_input_tax = False
        
        # Act
        self.tax._onchange_allocation_of_input_tax()

        # Assert
        self.assertEqual(self.tax.claim, 100, "Claim should be set to 100 when allocation_of_input_tax is False.")
        self.assertEqual(self.tax.non_claim, 0, "Non-Claim should be set to 0 when allocation_of_input_tax is False.")

    def test_check_claim_non_claim(self):
        # Arrange: Set up a record with valid values
        self.tax.write({'claim': 50.0, 'non_claim': 50.0})
        
        # Act & Assert: Attempt to create a record with invalid claim + non_claim sum
        with self.assertRaises(ValidationError, msg="The sum of 'Claim' and 'Non-Claim' must equal 100%."):
            self.tax.write({'claim': 101.0, 'non_claim': 0.0})
            self.tax._check_claim_non_claim()
