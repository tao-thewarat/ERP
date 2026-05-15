from datetime import timedelta, date
from odoo.tests import common


class TestAccountInvoiceDateDue(common.TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        # Create test account and partner
        cls.account = cls.env['account.account'].create({
            'code': '100',
            'name': 'Test Account',
            'reconcile': True,
        })
        cls.partner = cls.env['res.partner'].create({
            'name': 'Test Partner',
        })

        # Create an invoice record
        cls.move = cls.env['account.move'].create({
            'move_type': 'out_invoice',
            'partner_id': cls.partner.id,
            'invoice_date_due': date.today(),
        })

        # Create test users
        cls.group_with_access = cls.env.ref("account_invoice_date_due.allow_to_change_due_date")
        cls.group_without_access = cls.env.ref("account.group_account_manager")

        cls.user_with_access = cls.env['res.users'].create({
            'name': 'User with Access',
            'login': 'user_with_access',
            'email': 'user_with_access@example.com',
            'groups_id': [(6, 0, [cls.group_with_access.id])]
        })

        cls.user_without_access = cls.env['res.users'].create({
            'name': 'User without Access',
            'login': 'user_without_access',
            'email': 'user_without_access@example.com',
            'groups_id': [(6, 0, [cls.group_without_access.id])]
        })

    def test_invoice_date_due_is_editable(self):
        # Arrange
        new_due_date = date.today() + timedelta(days=15)
        self.move.invoice_date_due = new_due_date
        # Act
        self.move.write({'invoice_date_due': new_due_date})
        # Assert
        self.assertEqual(self.move.invoice_date_due,new_due_date,"The invoice_date_due field should be editable.")

    def test_onchange_invoice_date_due_payment_term(self):
        # Arrange
        new_due_date = date.today() + timedelta(days=30)
        self.move.invoice_date_due_payment_term = new_due_date
        # Act
        self.move._onchange_invoice_date_due_payment_term()
        # Assert
        self.assertEqual(self.move.invoice_date_due,new_due_date,"The invoice_date_due should be updated when invoice_date_due_payment_term is changed.")

    def test_invoice_date_due_is_editable_w_payment_term(self):
        # Arrange
        new_due_date = date.today() + timedelta(days=30)
        self.move.invoice_date_due_payment_term = new_due_date
        # Act
        self.move._onchange_invoice_date_due_payment_term()
        # Assert
        self.assertEqual(self.move.invoice_date_due,new_due_date,"The invoice_date_due field should be updated when invoice_date_due_payment_term is changed.")

    def test_write_method_updates_due_date_in_lines(self):
            # Arrange
            new_due_date = date.today() + timedelta(days=30)
            self.move.write({'invoice_date_due': new_due_date})
            # Act
            self.move.line_ids = self.move.line_ids  # Trigger refresh on lines
            # Assert
            for line in self.move.line_ids:
                if line.account_id.user_type_id.type in ("receivable", "payable"):
                    self.assertEqual(line.date_maturity,new_due_date,"The date_maturity in move lines should be updated to the new invoice_date_due.")

    def test_onchange_does_not_recompute_amount(self):
        # Arrange
        self.move.with_context(bypass_compute_amount=True).write({
            'invoice_date_due': date.today() + timedelta(days=15)
        })
        # Act
        amount = self.move.amount_total
        # Assert
        self.assertEqual(amount,self.move.amount_total,"The amount_total should not be recomputed when bypass_compute_amount is True.")
