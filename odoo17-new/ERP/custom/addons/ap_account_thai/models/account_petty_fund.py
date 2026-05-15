# -*- coding: utf-8 -*-


from odoo import api, fields, models, _
from odoo.exceptions import RedirectWarning, UserError, ValidationError
import logging

logger = logging.getLogger(__name__)


class AccountPettyFund(models.Model):
    _name="account.petty.fund"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order="name"
    
    def _balance(self):
        #vals={}
        str_out =''
        str_in =''
        for fund in self:
            amt=0.0
            fund_move = fund.env["account.cash.move"].search([('fund_id','=',fund.id)])
            
            for move in fund_move:
                if move.state!="posted":
                    continue
                # # # # # if move.petty_id and move.petty_id.state != 'posted':
                # # # # #     continue
                if move.type=='in':
                    str_in += str(move.id) + ','
                    amt += move.amount
                elif move.type=='out':
                    str_out += str(move.id) + ','
                    amt -= move.amount
            fund.balance=amt + fund.initial
            logger.debug("/////////// //////////// //////////////////////////" + str_in + " WWWWWWWWWWWWWW " + str_out )
        return True

    # # # # # # # # # @api.returns('self')
    # # # # # # # # # def _default_employee(self):
    # # # # # # # # #     return self.env['hr.employee'].sudo().search([('user_id', '=', self.env.uid)], limit=1)
        

    # # # # # # # # # employee_id = fields.Many2one('hr.employee', 'Employee', index=True,track_visibility='always', default= _default_employee)
    # # # # # # # # # branch_id = fields.Many2one('res.branch', related='employee_id.branch_id', string="Branch", readonly=True,store=True ,tracking=5)
    # # # # # # # # # department_id = fields.Many2one('hr.department', related='employee_id.department_id', string="Department", readonly=True,store=True ,tracking=5)

    @api.depends('employee_id')
    def _get_info(self):
        for obj in self:
            obj.branch_id = obj.department_id = False
            if obj.employee_id:
                user = obj.employee_id.user_id
                if user and user.branch_ids:

                    branch_ids = user.branch_ids.filtered(lambda a: a.company_id == self.company_id)
                    obj.branch_id = branch_ids[0].id if branch_ids else False

                if obj.employee_id.department_id :
                    obj.department_id = obj.employee_id.department_id.id



    employee_id = fields.Many2one('hr.employee', 'Employee', index=True, default=lambda self: self.env.user.employee_id ,track_visibility='always')
    branch_id = fields.Many2one('res.branch',string="Branch", readonly=True , compute= '_get_info' ,store=True,tracking=5)
    department_id = fields.Many2one('hr.department',string="Department", readonly=True , compute= '_get_info' ,store=True,tracking=5)





    name = fields.Char("Name",required=True)
    code = fields.Char("Code",required=True)
    initial = fields.Float("Initial Balance")
    max_amount = fields.Float("Max Amount",required=True,track_visibility='always')
    account_id = fields.Many2one("account.account","Account",domain=[('deprecated', '=', False)],required=True,index=True)
    balance = fields.Float(compute='_balance',string="Current Balance",track_visibility='always')
    notes = fields.Text("Notes")
    moves = fields.One2many("account.cash.move","fund_id","Cash Moves")
    active = fields.Boolean('Active',help="You can deactive instead of remove this Petty Cash Fund")
    # for multi-company
    # company_id = fields.Many2one('res.company','Company',default=lambda self: self.env.user.company_id,required=True,index=True)
    company_id = fields.Many2one('res.company','Company',default=lambda self: self.env.company,required=True,index=True)



    @api.model
    def create(self, vals):
        pay = super(AccountPettyFund, self).create(vals)
        pay._code()
        pay._maxamount()
        pay.active ='t'
        return pay

    def cmd_balance(self):
        for petty in self:
            petty._balance()


    def _maxamount(self):
        for petty in self:
            max_amount = petty.max_amount
            if max_amount > 1000000:
                raise UserError(_('Amount Maximum 1,000,000 Bath.'))

    
    def unlink(self):
        raise UserError(_('You cannot delete. You must cancel only.'))

    def _code(self):
        code = self.env['account.petty.fund'].search([('code','=',self.code)])
        if code:
            raise UserError(_(' Code was already (%s)'%(self.code)))

