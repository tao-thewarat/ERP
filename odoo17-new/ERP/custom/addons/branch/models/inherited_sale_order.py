# Part of BrowseInfo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    
    @api.model
    def default_get(self,fields):
        res = super(SaleOrder, self).default_get(fields)
        branch_id = warehouse_id = False
        if self.env.user.branch_id:
            branch_id = self.env.user.branch_id.id
        if branch_id:
            branched_warehouse = self.env['stock.warehouse'].search([('branch_id','=',branch_id)])
            if branched_warehouse:
                warehouse_id = branched_warehouse.ids[0]
        # else:
        #     warehouse_id = self._default_warehouse_id()
        #     warehouse_id = warehouse_id.id

        res.update({
            'branch_id' : branch_id,
            # 'warehouse_id' : warehouse_id
            })

        return res


    @api.returns('self')
    def _default_employee(self):
        return self.env['hr.employee'].sudo().search([('user_id', '=', self.env.uid)], limit=1)



    employee_id = fields.Many2one('hr.employee', 'Employee', readonly=False, states={'sale': [('readonly', True)]} , default= _default_employee)
    project_id = fields.Many2one('project.project', 'Project', track_visibility='always')
    department_id = fields.Many2one(
        'hr.department', string="Department",compute="_get_info", store=True, readonly=False, precompute=True,check_company=True)
    branch_id = fields.Many2one(
        'res.branch', string="Branch",compute="_get_info", store=True, readonly=True, precompute=True)
    
    def _prepare_invoice(self):
        res = super(SaleOrder, self)._prepare_invoice()
        res['branch_id'] = self.branch_id.id or False
        res['employee_id'] = self.employee_id.id or False
        res['department_id'] = self.department_id.id or False
        res['project_id'] = self.project_id.id or False
        return res

    @api.depends('employee_id','user_id')
    def _get_info(self):
        for obj in self:
            user = self.env.user
            company=  self.env.company
            department_id =  False
            if obj.employee_id:
                user = obj.employee_id.user_id
                # # # if user and user.branch_ids:
                # # #     branch = user.branch_ids.filtered(lambda x: x.company_id == company.id)
                # # # else:
                # # #     branch = self.env['res.branch'].sudo().search([('company_id', '=', company.id)], limit=1)
                # # # obj.branch_id = branch and branch.id or False
                if obj.employee_id.department_id :
                    department_id = obj.employee_id.department_id
                else:
                    department_id = self.env['hr.employee'].sudo().search([('user_id', '=', user.id)], limit=1).department_id
            obj.department_id = department_id and department_id.id or False
            obj.branch_id = user.branch_id and user.branch_id.id or False


    @api.onchange('branch_id')
    def _onchange_branch_id(self):
        selected_brach = self.branch_id
        if selected_brach:
            user_id = self.env['res.users'].browse(self.env.uid)
            user_branch = user_id.sudo().branch_id
            if user_branch and user_branch.id != selected_brach.id:
                raise UserError("Please select active branch only. Other may create the Multi branch issue. \n\ne.g: If you wish to add other branch then Switch branch from the header and set that.")