from odoo import models, fields, api

class ResPartnerEmail(models.Model):
    _name = 'res.partner.email.view'
    _description = 'Partner Email'
    _auto = False  # Disable auto-creation of the table, as we'll use a view instead

    name = fields.Char(string='Email Address') 
    commercial_partner_id = fields.Many2one('res.partner', string='Commercial Partner', readonly=True)
    email = fields.Char(string='Email', readonly=True)
    email_normalized = fields.Char(string='Normalized Email', readonly=True)

    @api.model
    def init(self):
        self.env.cr.execute("""
            DROP VIEW IF EXISTS res_partner_email_view;
        """)
        # Create the SQL view
        self.env.cr.execute("""
            CREATE OR REPLACE VIEW res_partner_email_view AS (
                SELECT
                    row_number() OVER() as id,
                    email_normalized as name,
                    commercial_partner_id,
                    email,
                    email_normalized
                FROM
                    res_partner
                WHERE
                    email IS NOT NULL
            )
        """)
