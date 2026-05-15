import base64
from odoo import api, fields, models, tools, _
from odoo.exceptions import ValidationError


class Users(models.Model):
    _inherit = "res.users"



    

    # digital_signature = fields.Binary(string="Signature")
    digital_signature = fields.Binary(string='signature', inverse='_compute_signature_web')
    digi_signature = fields.Binary(compute='_compute_signature_web', store=True, attachment=False)

    @api.depends('digital_signature')
    def _compute_signature_web(self):
        for user in self:
            img = user.digital_signature
            user.digi_signature = img and base64.b64encode(tools.image_process(base64.b64decode(img), size=(180, 0)))





class SaleOrder(models.Model):
    _inherit = 'sale.order'

    person_signature = fields.Binary(string='signature', inverse='_check_person_signature')
    notes = fields.Char(string="Note")
    signature_required = fields.Boolean(string='signature for sale order',related="company_id.signature_required")
    # sign_user_id = fields.Many2one('res.users', string="User", store=True)


    def _check_person_signature(self):
        for order in self:
            if order.signature_required:
                if not order.person_signature:
                    if order.state == 'draft':
                        raise ValidationError("Please sign the document to proceed.")







class reconfigsetting(models.TransientModel):
    _inherit = 'res.config.settings'

    signature_required = fields.Boolean('signature for sale order',readonly=False,related="company_id.signature_required")


class ResCompany(models.Model):
    _inherit = 'res.company' 

    signature_required = fields.Boolean('signature for sale order')   


