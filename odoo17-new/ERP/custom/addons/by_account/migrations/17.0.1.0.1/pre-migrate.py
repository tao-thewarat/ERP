from odoo import SUPERUSER_ID, api

def migrate(cr, version):
    cr.execute("""
        ALTER TABLE account_move
        DROP CONSTRAINT IF EXISTS uniq_partner_bill_no;
    """)
    