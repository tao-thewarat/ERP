from odoo import fields,models, api

class ResPartner(models.Model):
    _inherit = 'res.partner'
    
    billing_schedule_id = fields.Many2one('billing.schedule', string="Billing Schedule")
    is_non_vat = fields.Boolean( string="Non Vat" ,readonly=False,copy=False)

    def _get_complete_name(self):
        self.ensure_one()

        displayed_types = self._complete_name_displayed_types
        type_description = dict(self._fields['type']._description_selection(self.env))

        name = self.name or ''
        if self.company_name or self.parent_id:
            if not name and self.type in displayed_types:
                name = type_description[self.type]
            if not self.is_company:
                name = f"{self.commercial_company_name or self.sudo().parent_id.name}, {name}"
        return name.strip()



    @api.depends('complete_name', 'email', 'vat', 'state_id', 'country_id', 'commercial_company_name','branch')
    @api.depends_context('show_address', 'partner_show_db_id', 'address_inline', 'show_email', 'show_vat', 'show_branch')
    def _compute_display_name(self):
        name = super(ResPartner, self)._compute_display_name()
        for partner in self:
            # # if partner._context.get('show_branch') and partner.branch:
            # #     partner.display_name = f"{partner.display_name} ‒ {partner.branch}".strip()
            name = partner.complete_name

            if partner.parent_id and partner.street and partner.type  in ['invoice', 'delivery', 'other']:
                address = f"{'เลขที่ '}: {partner.street2 or partner.street}".strip()
                if partner.branch:
                    branch =  'สำนักงานใหญ่'  if partner.branch == '00000' else f"{'สาขา'}: {partner.branch}"
                    name = f"{name} ‒ {branch}".strip()

                if partner._context.get('show_name_address'):
                    name = name + "\n" + address
                elif partner._context.get('show_address'):
                    name = address + "\n" + name

                else:
                    name = address
            elif not partner.parent_id :
                if partner._context.get('show_address'):
                    name = name + "\n" + partner._display_address(without_company=True)
                if partner.branch:
                    branch =  'สำนักงานใหญ่'  if partner.branch == '00000' else f"{'สาขา'}: {partner.branch}"
                    name = f"{name} ‒ {branch}".strip()

            
            partner.display_name = name.strip()