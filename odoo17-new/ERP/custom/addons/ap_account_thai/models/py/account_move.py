# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import RedirectWarning, UserError, ValidationError
from odoo.addons.ac_account_thai.models.num2word import num2word
from odoo.tools.safe_eval import safe_eval

class AccountMove(models.Model):
    _inherit = "account.move"
    _CONTROL_STATE={"draft":[("readonly",False)]}

    @api.multi
    def _get_default_journal(self):
        super(AccountMove, self)._get_default_journal()
        return self.env.user.company_id.journal_id.id


    @api.multi
    @api.depends("wht_lines")
    def _assembly_type_other(self):
        partner = False
        for obj in self:
            base_40_1 = base_40_2 = base_40_3 = base_40_4a = base_40_4b_1_1 = base_40_4b_1_2 = base_40_4b_1_3 = base_40_4b_1_4 = base_40_4b_2_1 = base_40_4b_2_2 = base_40_4b_2_3 = base_40_4b_2_4 = base_40_4b_2_5 = base_section_3 = base_other = 0.0
            amount_40_1 = amount_40_2 = amount_40_3 = amount_40_4a = amount_40_4b_1_1 = amount_40_4b_1_2 = amount_40_4b_1_3 = amount_40_4b_1_4 = amount_40_4b_2_1 = amount_40_4b_2_2 = amount_40_4b_2_3 = amount_40_4b_2_4 = amount_40_4b_2_5 = amount_section_3 = amount_other = 0.0
            data_40_1 = data_40_1 = data_40_2 = data_40_3 = data_40_4a = data_40_4b_1_1 = data_40_4b_1_2 = data_40_4b_1_3 = data_40_4b_1_4 = data_40_4b_2_1 = data_40_4b_2_2 = data_40_4b_2_3 = data_40_4b_2_4 = data_40_4b_2_5 = data_section_3 = data_other = ''

            for wht in obj.wht_lines:
                partner = wht.partner_id and wht.partner_id.id or False
                if wht.assessable_type == '40_1':
                    base_40_1 += wht.base
                    amount_40_1 += wht.amount
                    data_40_1 = str(wht.date)+','+str(base_40_1)+','+str(amount_40_1)
                elif wht.assessable_type == '40_2':
                    base_40_2 += wht.base
                    amount_40_2 += wht.amount
                    data_40_2 = str(wht.date)+','+str(base_40_2)+','+str(amount_40_2)
                elif wht.assessable_type == '40_3':
                    base_40_3 += wht.base
                    amount_40_3 += wht.amount
                    data_40_3 = str(wht.date)+','+str(base_40_3)+','+str(amount_40_3)
                elif wht.assessable_type == '40_4a':
                    base_40_4a += wht.base
                    amount_40_4a += wht.amount
                    data_40_4a = str(wht.date)+','+str(base_40_4a)+','+str(amount_40_4a)
                elif wht.assessable_type == '40_4b_1.1':
                    base_40_4b_1_1 += wht.base
                    amount_40_4b_1_1 += wht.amount
                    data_40_4b_1_1 = str(wht.date)+','+str(base_40_4b_1_1)+','+str(amount_40_4b_1_1)
                elif wht.assessable_type == '40_4b_1.2':
                    base_40_4b_1_2 += wht.base
                    amount_40_4b_1_2 += wht.amount
                    data_40_4b_1_2 = str(wht.date)+','+str(base_40_4b_1_2)+','+str(amount_40_4b_1_2)
                elif wht.assessable_type == '40_4b_1.3':
                    base_40_4b_1_3 += wht.base
                    amount_40_4b_1_3 += wht.amount
                    data_40_4b_1_3 = str(wht.date)+','+str(base_40_4b_1_3)+','+str(amount_40_4b_1_3)
                elif wht.assessable_type == '40_4b_1.4':
                    base_40_4b_1_4 += wht.base
                    amount_40_4b_1_4 += wht.amount
                    data_40_4b_1_4 = str(wht.date)+','+str(base_40_4b_1_4)+','+str(amount_40_4b_1_4)
                elif wht.assessable_type == '40_4b_2.1':
                    base_40_4b_2_1 += wht.base
                    amount_40_4b_2_1 += wht.amount
                    data_40_4b_2_1 = str(wht.date)+','+str(base_40_4b_2_1)+','+str(amount_40_4b_2_1)
                elif wht.assessable_type == '40_4b_2.2':
                    base_40_4b_2_2 += wht.base
                    amount_40_4b_2_2 += wht.amount
                    data_40_4b_2_2 = str(wht.date)+','+str(base_40_4b_2_2)+','+str(amount_40_4b_2_2)
                elif wht.assessable_type == '40_4b_2.3':
                    base_40_4b_2_3 += wht.base
                    amount_40_4b_2_3 += wht.amount
                    data_40_4b_2_3 = str(wht.date)+','+str(base_40_4b_2_3)+','+str(amount_40_4b_2_3)
                elif wht.assessable_type == '40_4b_2.4':
                    base_40_4b_2_4 += wht.base
                    amount_40_4b_2_4 += wht.amount
                    data_40_4b_2_4 = str(wht.date)+','+str(base_40_4b_2_4)+','+str(amount_40_4b_2_4)
                elif wht.assessable_type == '40_4b_2.5':
                    base_40_4b_2_5 += wht.base
                    amount_40_4b_2_5 += wht.amount
                    data_40_4b_2_5 = str(wht.date)+','+str(base_40_4b_2_5)+','+str(amount_40_4b_2_5)
                elif wht.assessable_type == 'section_3':
                    base_section_3 += wht.base
                    amount_section_3 += wht.amount
                    data_section_3 += str(wht.date)+','+str(base_section_3)+','+str(amount_section_3)
                elif wht.assessable_type == 'other':
                    base_other += wht.base
                    amount_other += wht.amount
                    data_other = str(wht.date)+','+str(base_other)+','+str(amount_other)+','+str(wht.name)
            obj.assembly_type_other = data_other
            obj.assembly_type_40_1 = data_40_1
            obj.assembly_type_40_2 = data_40_2
            obj.assembly_type_40_3 = data_40_3
            obj.assembly_type_40_4a = data_40_4a
            obj.assembly_type_40_4b_1_1 = data_40_4b_1_1
            obj.assembly_type_40_4b_1_2 = data_40_4b_1_2
            obj.assembly_type_40_4b_1_3 = data_40_4b_1_3
            obj.assembly_type_40_4b_1_4 = data_40_4b_1_4
            obj.assembly_type_40_4b_2_1 = data_40_4b_2_1
            obj.assembly_type_40_4b_2_2 = data_40_4b_2_2
            obj.assembly_type_40_4b_2_3 = data_40_4b_2_3
            obj.assembly_type_40_4b_2_4 = data_40_4b_2_4
            obj.assembly_type_40_4b_2_5 = data_40_4b_2_5
            obj.assembly_type_section_3 = data_section_3
            obj.partner_wht_id = partner

    def _get_amount_word_wht(self):
        amount = 0.0
        for obj in self:
            for wht in obj.wht_lines:
                amount += wht.amount
            obj.amount_word_wht = num2word(amount,l='th_TH')


    @api.depends("wht_lines")
    def _amount_base_wht(self):
        amount_base_wht=0.0
        amount_wht=0.0
        for obj in self:
            for wht in obj.wht_lines:
                amount_wht += wht.type_tax_use=="purchase" and wht.amount or 0.0
                amount_base_wht += wht.type_tax_use=="purchase" and wht.base or 0.0
            obj.amount_base_wht = amount_base_wht
            obj.amount_wht = amount_wht

    def get_asset_count(self):
        for obj in self:
            asset_count = 0
            asset = obj.env['account.asset.asset'].search([('move_id','=',obj.id)])
            for assets in asset:
                asset_count += 1
            obj.asset_count = asset_count


    # @api.returns('self')
    # def _default_department(self):
    #     return self.env['hr.employee'].sudo().search([('user_id', '=', self.env.uid)], limit=1).department_id


    # Fields
    vat_lines = fields.One2many('account.tax.line', 'move_id', string='VAT Lines', domain=[('tax_id.tax_group_id.tax_type', '=', 'vat')], readonly=1, states=_CONTROL_STATE)
    wht_lines = fields.One2many('account.tax.line', 'move_id', string='WHT Lines', domain=[('tax_id.tax_group_id.tax_type', '=', 'wht')], readonly=1, states=_CONTROL_STATE)
    journal_id = fields.Many2one('account.journal', string='Journal', required=True, states={'posted': [('readonly', True)]}, default=_get_default_journal,index=True)

    cash_moves = fields.One2many('account.cash.move', 'move_id', string='Cash',)
    cheques = fields.One2many('account.cheque', 'move_id', string='Cheques',)
    credit_cards = fields.One2many('account.credit.card', 'move_id', string='Credit Cards',)
    bank_moves = fields.One2many('account.bank.move', 'move_id', string='Transfer',)

    revert_id = fields.Many2one('account.move', string='Revert Entry',
        readonly=True, index=True, copy=False,
        help="Link to the Reverse Entries.")

    ref = fields.Char(string='Reference', copy=False, readonly=1, states=_CONTROL_STATE)
    origin = fields.Char(string="Source Document")
    aref = fields.Reference([('account.invoice', 'Invoice'),('account.voucher','Voucher'),('account.payment', 'Payment'),('account.petty.payment', 'Petty Cash Payment'),('account.petty.received', 'Petty Cash Received'),('account.advance', 'Advance'),('account.advance.clear', 'Advance Clear'),('account.bank.move','Bank Transaction'),('account.bank.transfer','Bank Transfer'),('account.cheque.move','Cheque Transaction'),('account.cheque.transfer','Cheque Transfer'),('account.credit.card.move','Credit Card Transaction'),('hr.expense.sheet','Expense Sheet')],string ='Relate To',index=True)

    amount_wht = fields.Monetary(string='WHT', readonly=True, compute='_amount_base_wht')
    assembly_type_40_1 = fields.Char("40_1", compute="_assembly_type_other", readonly=True)
    assembly_type_40_2 = fields.Char("40_2", compute="_assembly_type_other", readonly=True)
    assembly_type_40_3 = fields.Char("40_3", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4a = fields.Char("40_4a", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_1_1 = fields.Char("40_4b_1_1", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_1_2 = fields.Char("40_4b_1_2", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_1_3 = fields.Char("40_4b_1_3", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_1_4 = fields.Char("40_4b_1_4", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_2_1 = fields.Char("40_4b_2_1", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_2_2 = fields.Char("40_4b_2_2", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_2_3 = fields.Char("40_4b_2_3", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_2_4 = fields.Char("40_4b_2_4", compute="_assembly_type_other", readonly=True)
    assembly_type_40_4b_2_5 = fields.Char("40_4b_2_5", compute="_assembly_type_other", readonly=True)
    assembly_type_section_3 = fields.Char("40_4b_section_3", compute="_assembly_type_other", readonly=True)
    assembly_type_other = fields.Char("40_4b_other", compute="_assembly_type_other", readonly=True)
    amount_base_wht = fields.Monetary(string='WHT Base', readonly=True, compute='_amount_base_wht')
    amount_word_wht =  fields.Char(string="Amount Word Wht", readonly=True , compute= '_get_amount_word_wht')
    partner_wht_id = fields.Many2one("res.partner", "Partner" , compute="_assembly_type_other", readonly=True)

    asset_count = fields.Integer("Count Fixed Asset", compute="get_asset_count", default=0)

    project_id = fields.Many2one('project.project', 'Project', track_visibility='always')
    # department_id = fields.Many2one('hr.department', 'Department', default= _default_department)
    department_id = fields.Many2one('hr.department', 'Department')
    branch_id = fields.Many2one('res.branch', string="Branch",track_visibility='always')


    @api.multi
    def assert_balanced(self):
        if not self.ids:
            return True
        prec = self.env['decimal.precision'].precision_get('Account')

        self._cr.execute("""\
            SELECT      move_id
            FROM        account_move_line
            WHERE       move_id in %s
            GROUP BY    move_id
            HAVING      abs(sum(debit) - sum(credit)) > %s
            """, (tuple(self.ids), 10 ** (-max(5, prec))))
        if len(self._cr.fetchall()) != 0:
            raise UserError(_("Cannot create unbalanced journal entry."))
        return True



    @api.multi
    def unpost(self):
        invoice = self._context.get('invoice', False)
        self._post_validate()
        for move in self:
            move.line_ids.create_analytic_lines()
            if move.name == '/':
                new_name = False
                journal = move.journal_id

                if invoice and invoice.move_name and invoice.move_name != '/':
                    new_name = invoice.move_name
                    for  vat in invoice.vat_lines:
                        vat.update({'state': 'draft'})
                    for  wht in invoice.wht_lines:
                        wht.update({'state': 'draft'})
                else:
                    if journal.sequence_id:
                        # If invoice is actually refund and journal has a refund_sequence then use that one or use the regular one
                        sequence = journal.sequence_id
                        if invoice and invoice.type in ['out_refund', 'in_refund'] and journal.refund_sequence:
                            if not journal.refund_sequence_id:
                                raise UserError(_('Please define a sequence for the credit notes'))
                            sequence = journal.refund_sequence_id

                        new_name = sequence.with_context(ir_sequence_date=move.date).next_by_id()
                    else:
                        raise UserError(_('Please define a sequence on the journal.'))

                if new_name:
                    move.name = new_name
        return self.write({'state': 'draft'})





    @api.multi
    def post(self):
        super(AccountMove, self).post()
        for obj in self:
            
            # for line in obj.line_ids:
            #     if not line.payment_id:      
            #         line.write({
            #             'department_id': obj.department_id and obj.department_id.id or False ,
            #             'project_id': obj.project_id and obj.project_id.id or False ,
            #             'branch_id': obj.branch_id and obj.branch_id.id or False ,
            #             })

            ref_name = ''
            type_tax_use = ''
            for line in obj.wht_lines:
                if line.tax_id.type_tax_use=='purchase' :
                    if not ref_name:
                        ref_name = self._set_sequence_wht()
                    type_tax_use = "purchase"
                elif line.tax_id.type_tax_use=='sale' :
                    type_tax_use = "sale"
                # if line.manual:
                #     line.update({'move_id': obj.id,'ref': ref_name,'type_tax_use':type_tax_use,'state': 'open'})

                line.update({'move_id': obj.id,'ref': ref_name,'type_tax_use':type_tax_use,'state': 'open'})
            for  vat in obj.vat_lines:
                vat.update({'state': 'open'})


    def _set_sequence_wht(self):
        if not self:
            return
        seq = 'wht.purchase'
        sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.company_id.id)])
        sequence_id = sequence_id and sequence_id[0] or False
        if sequence_id:
            res = sequence_id.with_context(ir_sequence_date=self.date).next_by_id()
        else:
            raise UserError(_('Plase set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))
        return res


    @api.multi
    def reverse_moves(self, date=None, journal_id=None):
        date = date or fields.Date.today()
        
        reversed_moves = self.env['account.move']
        for ac_move in self:

            # if ac_move.revert_id:
            #     raise UserError(_('This entry already revert %d , %d ' % (ac_move.id,ac_move.revert_id) ))

            reversed_move = ac_move._reverse_move(date=date,
                                                  journal_id=journal_id)
            
            reversed_moves |= reversed_move
        if reversed_moves:
            reversed_moves._post_validate()
            reversed_moves.post()
            self.write({"revert_id": reversed_moves.id})
            return [x.id for x in reversed_moves]
        return []

    @api.multi
    def _reverse_move(self, date=None, journal_id=None):
        reversed_move = super(AccountMove,self)._reverse_move(date,journal_id)
        move_line = self.env['account.move.line'].search([('move_id','=', reversed_move.id)])
        for move_lines in move_line:
            if move_lines.credit == 0.00:
                move_lines.write({'code': 'Dr.'})
            elif  move_lines.debit == 0.00:
                move_lines.write({'code': 'Cr.'})
        return reversed_move

    #แบบใหม่
    # @api.multi
    # def _reverse_move(self, date=None, journal_id=None):
    #     self.ensure_one()
    #     reversed_move = self.copy(default={
    #         'date': date,
    #         'journal_id': journal_id.id if journal_id else self.journal_id.id,
    #         'ref': _('reversal of: ') + self.name})
    #     for acm_line in reversed_move.line_ids.with_context(check_move_validity=False):
    #         acm_line.write({
    #             'debit': acm_line.credit,
    #             'credit': acm_line.debit,
    #             'date_maturity': acm_line.date_maturity,
    #             'amount_currency': -acm_line.amount_currency
    #         })

    #     move_line = self.env['account.move.line'].search([('move_id','=', reversed_move.id)])
    #     for move_lines in move_line:
    #         if move_lines.credit == 0.00:
    #             move_lines.write({'code': 'Dr.'})
    #         elif  move_lines.debit == 0.00:
    #             move_lines.write({'code': 'Cr.'})

    #     return reversed_move



    @api.multi
    def unlink(self):
        check = [(obj) for obj in self if obj.state not in ('draft') or (obj.name and obj.name != '/')]
        if check:
            raise UserError(_('You cannot delete. You must cancel only.'))
        else:
            return super(AccountMove, self).unlink()

    @api.multi
    def action_view_asset(self):
        xml_id = "ac_account_thai.action_account_asset_asset_form_ac_thai"
        if xml_id:
            result = self.env.ref(xml_id).read()[0]
            asset_domain = safe_eval(result['domain'])
            asset_domain.append(('move_id', '=',self.id ))
            result['domain'] = asset_domain
            return result
        return True

class AccountMoveLine(models.Model):
    _inherit = "account.move.line"
    _order = "date desc, move_id desc, debit desc, credit desc"

    @api.depends('analytic_tag_ids')
    def _type_tag(self):
        type_tag = 't'
        for obj in self:
            if obj.analytic_tag_ids:
                type_tag = 'f'
            else:
                type_tag = 't'
        obj.type_tag = type_tag
        return type_tag

    type_tag = fields.Char("type tag",compute ="_type_tag",default='t')
    state = fields.Selection(related='move_id.state', string='Status')
    code = fields.Char(string="Dr./Cr.")
    voucher_id = fields.Many2one('account.voucher', string='Voucher', ondeleted='cascade')
    advance_id = fields.Many2one('account.advance', string='Advance', ondeleted='cascade')
    advance_clear_id = fields.Many2one('account.advance.clear', string='Advance Clear', ondeleted='cascade')
    asset_id = fields.Many2one("account.asset.asset", "Asset", readonly=True,copy=False, index=True)

    # project_id = fields.Many2one('project.project', related='move_id.project_id', string='Project', store=True, readonly=True)
    # department_id = fields.Many2one('hr.department', related='move_id.department_id', string='Department', store=True, readonly=True)
    # branch_id = fields.Many2one('res.branch', related='move_id.branch_id', string='Branch', store=True, readonly=True)


    project_id = fields.Many2one('project.project', 'Project',related=False,store=True, readonly=False)
    department_id = fields.Many2one('hr.department', 'Department',related=False,store=True, readonly=False)
    branch_id = fields.Many2one('res.branch', string="Branch" ,related=False,store=True, readonly=False)




    @api.multi
    def reconcile(self, writeoff_acc_id=False, writeoff_journal_id=False):
        # Empty self can happen if the user tries to reconcile entries which are already reconciled.
        # The calling method might have filtered out reconciled lines.
        if not self:
            return True

        #Perform all checks on lines
        company_ids = set()
        all_accounts = []
        partners = set()
        for line in self:
            invoice = line.invoice_id
            company_ids.add(line.company_id.id)
            all_accounts.append(line.account_id)
            if (line.account_id.internal_type in ('receivable', 'payable')):
                partners.add(line.partner_id.id)
            if line.reconciled:
                raise UserError(_('You are trying to reconcile some entries that are already reconciled!'))
        if len(company_ids) > 1:
            raise UserError(_('To reconcile the entries company should be the same for all entries!'))
        if len(set(all_accounts)) > 1:
            raise UserError(_('Entries are not of the same account!'))
        if invoice and not all_accounts[0].reconcile:
            raise UserError(_('The account %s (%s) is not marked as reconciliable !') % (all_accounts[0].name, all_accounts[0].code))
        #if len(partners) > 1:
            #raise UserError(_('The partner has to be the same on all lines for receivable and payable accounts!'))

        #reconcile everything that can be
        remaining_moves = self.auto_reconcile_lines()

        #if writeoff_acc_id specified, then create write-off move with value the remaining amount from move in self
        if writeoff_acc_id and writeoff_journal_id and remaining_moves:
            all_aml_share_same_currency = all([x.currency_id == self[0].currency_id for x in self])
            writeoff_vals = {
                'account_id': writeoff_acc_id.id,
                'journal_id': writeoff_journal_id.id
            }
            if not all_aml_share_same_currency:
                writeoff_vals['amount_currency'] = False
            writeoff_to_reconcile = remaining_moves._create_writeoff(writeoff_vals)
            #add writeoff line to reconcile algo and finish the reconciliation
            remaining_moves = (remaining_moves + writeoff_to_reconcile).auto_reconcile_lines()
            return writeoff_to_reconcile
        return True

    @api.model
    def create(self, vals):
        res =  super(AccountMoveLine,self).create(vals)
        for obj in res:
            if obj.credit == 0.0:
                res.update({'code':'Dr.'})
            elif obj.debit == 0.0:
                res.update({'code':'Cr.'})
        return res
