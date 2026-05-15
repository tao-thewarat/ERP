from odoo import _, api, fields, models
from odoo.exceptions import UserError


class TaxReportWizard(models.TransientModel):

    _inherit = 'tax.report.wizard'

    allocation_of_input_tax = fields.Boolean(
        string='Allocation of Input Tax',
        default=True,
    )
    
    computed_address = fields.Char(compute='_compute_address')

    @api.depends('company_id.country_id')
    def _compute_address(self):
        for record in self:
            if record.company_id.country_id:
                address_fields = record.company_id.country_id.get_address_fields()
                if not address_fields:
                    address_fields = ['street', 'street2', 'city', 'state_name', 'zip']
                address_parts = []
                for field in address_fields:
                    value = getattr(record.company_id, field, '')
                    if isinstance(value, str) and value:
                        address_parts.append(value)
                record.computed_address = ' '.join(address_parts)
            else:
                record.computed_address = ''

    @api.onchange('tax_id')
    def _onchange_tax_id(self):
        if self.tax_id:
            tax_record = self.env['account.tax'].browse(self.tax_id.id)
            self.allocation_of_input_tax = tax_record.allocation_of_input_tax
        else:
            self.allocation_of_input_tax = False

    @api.onchange('allocation_of_input_tax')
    def _onchange_allocation_of_input_tax(self):
        if self.tax_id:
            tax_record = self.env['account.tax'].browse(self.tax_id.id)
            if self.allocation_of_input_tax != tax_record.allocation_of_input_tax:
                self.allocation_of_input_tax = False
        else:
            self.allocation_of_input_tax = False

    def _query_select_tax(self):
        select_tax = super(TaxReportWizard, self)._query_select_tax()
        if self.allocation_of_input_tax:
            # Concatenate additional fields to the query string
            select_tax = select_tax.replace('sum(tax_amount)','sum(vat_summary)')
            select_tax += """
                , claim_value
                , claim_vat_value 
                , non_claim_value
                , non_claim_vat_value
                , sum(tax_base_amount) + sum(vat_summary) total_tax_base_value
                , true allocation_of_input_tax
                , print_partner_display_name
                , print_partner_vat_code
                , print_partner_tax_branch
                , name_ref
                , vat_summary
            """
        else:
            select_tax += """
                , print_partner_display_name
                , print_partner_vat_code
                , print_partner_tax_branch
                , name_ref
            """
        return select_tax

    def _query_select_sub_tax(self):
        sub_tax = super(TaxReportWizard, self)._query_select_sub_tax()
        if self.allocation_of_input_tax:
            # Concatenate additional fields to the query string
            sub_tax += """
                ,t.claim_value as claim_value
                ,t.claim_vat_value as claim_vat_value
                ,t.non_claim_value as non_claim_value
                ,t.non_claim_vat_value as non_claim_vat_value
                ,print_partner_display_name as print_partner_display_name
                ,print_partner_vat_code as print_partner_vat_code
                ,print_partner_tax_branch as print_partner_tax_branch
                ,ml.move_name as name_ref
                ,t.claim_vat_value + t.non_claim_vat_value as vat_summary
            """
        else:
             sub_tax += """
                ,print_partner_display_name as print_partner_display_name
                ,print_partner_vat_code as print_partner_vat_code
                ,print_partner_tax_branch as print_partner_tax_branch
                ,ml.move_name as name_ref
            """
        return sub_tax

    def _query_groupby_tax(self):
        groupby_tax = super(TaxReportWizard, self)._query_groupby_tax()
        if self.allocation_of_input_tax:
            # Concatenate additional fields to the query string
            groupby_tax += """
                , claim_value
                , claim_vat_value 
                , non_claim_value
                , non_claim_vat_value
                , print_partner_display_name
                , print_partner_vat_code
                , print_partner_tax_branch
                , name_ref
                , vat_summary
            """
        else:
            groupby_tax += """
                , print_partner_display_name
                , print_partner_vat_code
                , print_partner_tax_branch
                , name_ref
            """
        return groupby_tax

    def _compute_results(self):

        self.ensure_one()
        domain = self._domain_where_clause_tax()
        self._cr.execute(
            """
            select {}
            from (
                select {}
                from account_move_tax_invoice t
                join account_move_line ml on ml.id = t.move_line_id
                join account_move m on m.id = ml.move_id
                where {}
                AND m.sequence_number != 0
                and t.tax_invoice_number is not null
                and ml.account_id in (select distinct account_id
                                        from account_tax_repartition_line
                                        where account_id is not null
                                        and tax_id = %s)
                and ml.tax_line_id = %s
                -- query condition with normal report date by report date
                -- and late report date within range date end
                and (
                    (t.report_date >= %s and t.report_date <= %s)
                    or (
                        t.report_late_mo != '0' and
                        EXTRACT(MONTH FROM t.report_date) <= %s and
                        EXTRACT(YEAR FROM t.report_date) <= %s and
                        EXTRACT(MONTH FROM t.report_date) >= %s and
                        EXTRACT(YEAR FROM t.report_date) >= %s
                    )
                )
                and ml.company_id = %s
                and t.reversed_id is null
            ) a
            group by {}
            order by tax_date, tax_invoice_number
        """.format(
                self._query_select_tax(),
                self._query_select_sub_tax(),
                domain,
                self._query_groupby_tax(),
            ),
            (
                self.tax_id.id,
                self.tax_id.id,
                self.date_from,
                self.date_to,
                self.date_to.month,
                self.date_to.year,
                self.date_from.month,
                self.date_from.year,
                self.company_id.id
            ),
        )

        tax_report_results = self._cr.dictfetchall()
        ReportLine = self.env['tax.report.view']
        self.results = False
        for line in tax_report_results:
            self.results += ReportLine.new(line)

class TaxReportView(models.TransientModel):
    _inherit = 'tax.report.view'

    claim_value = fields.Float()
    claim_vat_value = fields.Float()
    non_claim_value = fields.Float()
    non_claim_vat_value = fields.Float()
    total_tax_base_value = fields.Float()
    allocation_of_input_tax = fields.Boolean()
    print_partner_display_name = fields.Char()
    print_partner_vat_code = fields.Char()
    print_partner_tax_branch = fields.Char()
    name_ref = fields.Char()
    vat_summary = fields.Float()
