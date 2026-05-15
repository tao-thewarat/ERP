from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError


class TestResPartner(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        pass

    @classmethod
    def tearDownClass(cls):
        pass
        super().tearDownClass()

    def setUp(self):
        super().setUp()
        self.partner_data = self.env['res.partner'].create({
            'name': 'Super Service Supplier',
            'enable_send_po_manual': False,
            'enable_send_po_email': False,
            'enable_send_po_edi': False,
            'po_email': '',
            'po_edi_email': ''
        })

    def tearDown(self):
        self.partner_data.unlink()
        super().tearDown()

    def test_validate_email_format_return_true(self):
        valid_emails = ['test@example.com', 'valid.email@domain.com']
        result = self.partner_data._validate_email_format(valid_emails)
        self.assertTrue(result, 'Expected the validation to pass for valid emails')

    def test_validate_email_format_raise_error(self):
        invalid_emails = ['invalid_email', 'another_invalid_email@']
        with self.assertRaises(ValidationError):
            self.partner_data._validate_email_format(invalid_emails)

    def test_check_email_requirements_return_true(self):
        email_string = 'test@example.com,valid.email@domain.com'
        error_type = 'Email'
        result = self.partner_data._check_email_requirements(email_string, error_type)
        self.assertTrue(result, 'Expected the validation to pass for valid emails')

    def test_check_email_requirements_raise_error(self):
        email_string = ''
        contact_type = 'Email'
        result, error_message = self.partner_data._check_email_requirements(email_string, contact_type)

        if not result:
            with self.assertRaises(ValidationError) as cm:
                raise ValidationError(error_message)

        self.assertEqual(str(cm.exception), 'Please provide an email address for sending PO by Email')

    def test_create_without_error(self):
        partner = self.env['res.partner'].create({
            'name': 'Test Partner',
            'enable_send_po_email': True,
            'po_email': 'test@example.com,valid.email@domain.com',
        })
        self.assertTrue(partner, 'Expected the partner to be created without errors')
        self.assertTrue(partner.enable_send_po_email, 'Expected enable_send_po_email to be True')
        self.assertEqual(partner.po_email, 'test@example.com,valid.email@domain.com')

    def test_create_with_validation_error(self):
        with self.assertRaises(ValidationError):
            self.env['res.partner'].create({
                'name': 'Test Partner',
                'enable_send_po_email': True,
                'po_email': 'invalid_email',
            })

    def test_update_without_error(self):
        data_with_email = self.partner_data.copy_data()[0]
        data_with_email.update({
            'enable_send_po_email': True,
            'po_email': 'test@example.com'
        })

        partner = self.env['res.partner'].create(data_with_email)
        self.assertTrue(partner.enable_send_po_email, 'Expected enable_send_po_email to be True')
        self.assertEqual(partner.po_email, 'test@example.com')

    def test_update_with_validation_error(self):
        data_without_email = self.partner_data.copy_data()[0]
        data_without_email.update({
            'enable_send_po_email': True,
            'po_email': ' '
        })

        with self.assertRaises(ValidationError):
            self.env['res.partner'].create(data_without_email)
