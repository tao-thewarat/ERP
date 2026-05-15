from odoo import models


class Http(models.AbstractModel):
    _inherit = 'ir.http'

    def session_info(self):
        session_info = super().session_info()
        user = self.env.user
        if session_info.get('is_internal_user') and session_info.get(
            'user_companies'
        ):
            # This block of code comes from the odoo/addons/web/models/ir_http.py
            # We need sudo since a user may not have access to ancestor companies
            disallowed_ancestor_companies_sudo = (
                user.company_ids.sudo().parent_ids - user.company_ids
            )
            all_companies_in_hierarchy_sudo = (
                disallowed_ancestor_companies_sudo + user.company_ids
            )
            user_companies = session_info.get('user_companies')
            allowed_companies = user_companies.get('allowed_companies')
            for company_id in allowed_companies:
                company = allowed_companies.get(company_id)
                comp = user.company_ids.filtered(lambda c: c.id == company_id)
                company['code'] = comp.code
                company['short_name'] = comp.short_name
                company['branch'] = comp.branch
                company['formatted_name'] = comp.display_name
        return session_info
