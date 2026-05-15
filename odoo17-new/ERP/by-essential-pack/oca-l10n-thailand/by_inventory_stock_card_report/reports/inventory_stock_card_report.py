import ast

from odoo import api, fields, models, tools
from odoo.tools.safe_eval import safe_eval


class ImexInventoryReport(models.Model):
    _name = "inventory.stock.card.report"
    _description = "Inventory Stock Card Report"
    _auto = False

    company_id = fields.Many2one(comodel_name="res.company", readonly=True)
    product_id = fields.Many2one(comodel_name="product.product", readonly=True)
    product_uom = fields.Many2one(comodel_name="uom.uom", readonly=True)
    product_category = fields.Many2one(
        comodel_name="product.category", readonly=True)
    avg_cost = fields.Float(digits='Product Price',
                            readonly=True, group_operator=None)
    initial = fields.Float(readonly=True)
    initial_amount = fields.Float(readonly=True)
    product_in = fields.Float(readonly=True)
    product_in_amount = fields.Float(readonly=True)
    product_vendor_return = fields.Float(readonly=True)
    product_vendor_return_amount = fields.Float(readonly=True)
    product_out = fields.Float(readonly=True)
    product_out_amount = fields.Float(readonly=True)
    product_customer_return = fields.Float(readonly=True)
    product_customer_return_amount = fields.Float(readonly=True)
    adjust_in = fields.Float(readonly=True)
    adjust_in_amount = fields.Float(readonly=True)
    adjust_out = fields.Float(readonly=True)
    adjust_out_amount = fields.Float(readonly=True)
    re_value_amount = fields.Float(readonly=True)
    balance = fields.Float(readonly=True)
    amount = fields.Float(readonly=True)

    def _get_ids(self, model_name, search_domain):
        records = self.env[model_name].search(search_domain)
        return tuple(records.ids) if records else (-1,)

    def _get_product_category_ids(self, product_category_ids):
        return tuple(product_category_ids) if product_category_ids else self._get_ids("product.category", [])

    def _get_product_ids(self, product_ids, product_category_ids):
        if product_ids:
            return tuple(product_ids)
        if product_category_ids:
            domain = [('categ_id', 'child_of', product_category_ids)]
        else:
            domain = [("active", "=", True)]
        return self._get_ids("product.product", domain)

    def _get_company_ids(self, company_ids):
        return tuple(company_ids) if company_ids else self._get_ids("res.company", [("active", "=", True)])

    @property
    def _table_query(self):
        filters = self._context.get('filters', {})
        date_from = filters.get('date_from', "1900-01-01")
        date_to = filters.get('date_to', fields.Date.context_today(self))
        is_groupby_location = filters.get('is_groupby_location', False)

        product_category_ids = self._get_product_category_ids(
            filters.get('product_category_ids'))
        product_ids = self._get_product_ids(
            filters.get('product_ids'), product_category_ids)
        company_ids = self._get_company_ids(filters.get('company_ids'))

        query = """
            WITH last_avg_cost AS (
                SELECT 
                    svl.product_id, 
                    svl.company_id, 
                    svl.avg_cost,
                    ROW_NUMBER() OVER(PARTITION BY svl.product_id, svl.company_id ORDER BY svl.create_date DESC) AS rn
                FROM 
                    stock_valuation_layer svl
            )
            SELECT
                min(svl.id) AS id,
                company.id as company_id,
                svl.product_id,
                template.uom_id AS product_uom,
                template.categ_id AS product_category,
                COALESCE(lac.avg_cost, 0) AS avg_cost,
                
                -- Initial quantities and values
                SUM(CASE WHEN svl.create_date < %s THEN svl.quantity ELSE 0 END) AS initial,
                SUM(CASE WHEN svl.create_date < %s THEN svl.value ELSE 0 END) AS initial_amount,

                -- Product In quantities and values
                SUM(CASE WHEN svl.create_date BETWEEN %s AND %s AND location_src.usage = 'supplier' 
                    THEN svl.quantity ELSE 0 END) AS product_in,
                SUM(CASE WHEN svl.create_date BETWEEN %s AND %s AND location_src.usage = 'supplier' 
                    THEN svl.value ELSE 0 END) AS product_in_amount,

                -- Vendor Return quantities and values
                SUM(CASE WHEN svl.create_date BETWEEN %s AND %s AND location_dest.usage = 'supplier' 
                    THEN svl.quantity ELSE 0 END) AS product_vendor_return,
                SUM(CASE WHEN svl.create_date BETWEEN %s AND %s AND location_dest.usage = 'supplier' 
                    THEN svl.value ELSE 0 END) AS product_vendor_return_amount,

                -- Product Out quantities and values
                SUM(CASE WHEN svl.create_date BETWEEN %s AND %s AND location_dest.usage = 'customer' 
                    THEN svl.quantity ELSE 0 END) AS product_out,
                SUM(CASE WHEN svl.create_date BETWEEN %s AND %s AND location_dest.usage = 'customer' 
                    THEN svl.value ELSE 0 END) AS product_out_amount,

                -- Customer Return quantities and values
                SUM(CASE WHEN svl.create_date BETWEEN %s AND %s AND location_src.usage = 'customer' 
                    THEN svl.quantity ELSE 0 END) AS product_customer_return,
                SUM(CASE WHEN svl.create_date BETWEEN %s AND %s AND location_src.usage = 'customer' 
                    THEN svl.value ELSE 0 END) AS product_customer_return_amount,

                -- Adjustments In and Out
                SUM(CASE WHEN svl.create_date BETWEEN %s AND %s AND location_src.usage = 'inventory' 
                    THEN svl.quantity ELSE 0 END) AS adjust_in,
                SUM(CASE WHEN svl.create_date BETWEEN %s AND %s AND location_src.usage = 'inventory' 
                    THEN svl.value ELSE 0 END) AS adjust_in_amount,

                SUM(CASE WHEN svl.create_date BETWEEN %s AND %s AND location_dest.usage = 'inventory' 
                    THEN svl.quantity ELSE 0 END) AS adjust_out,
                SUM(CASE WHEN svl.create_date BETWEEN %s AND %s AND location_dest.usage = 'inventory' 
                    THEN svl.value ELSE 0 END) AS adjust_out_amount,

                -- Revaluation amount
                SUM(CASE WHEN svl.create_date BETWEEN %s AND %s AND move.id IS NULL 
                    THEN svl.value ELSE 0 END) AS re_value_amount,

                -- Total Qty and Amount
                SUM(CASE WHEN svl.create_date BETWEEN %s AND %s THEN svl.quantity ELSE 0 END) AS balance,
                SUM(CASE WHEN svl.create_date BETWEEN %s AND %s THEN svl.value ELSE 0 END) AS amount

            FROM stock_valuation_layer svl
            LEFT JOIN stock_move move ON move.id = svl.stock_move_id
            LEFT JOIN stock_move_line move_line ON move_line.move_id = move.id
            LEFT JOIN stock_location location_src ON move_line.location_id = location_src.id
            LEFT JOIN stock_location location_dest ON move_line.location_dest_id = location_dest.id
            LEFT JOIN product_product product ON svl.product_id = product.id
            LEFT JOIN product_template template ON product.product_tmpl_id = template.id
            LEFT JOIN res_company company ON company.id = svl.company_id
            LEFT JOIN last_avg_cost lac ON lac.product_id = svl.product_id AND lac.company_id = svl.company_id AND lac.rn = 1
            WHERE product.id in %s
            AND template.categ_id in %s
            AND company.id in %s
            GROUP BY company.id, template.categ_id, svl.product_id, template.uom_id, lac.avg_cost
        """

        params = (
            date_from, date_from,
            date_from, date_to,
            date_from, date_to,
            date_from, date_to,
            date_from, date_to,
            date_from, date_to,
            date_from, date_to,
            date_from, date_to,
            date_from, date_to,
            date_from, date_to,
            date_from, date_to,
            date_from, date_to,
            date_from, date_to,
            date_from, date_to,
            date_from, date_to,
            date_from, date_to,
            product_ids, product_category_ids, company_ids
        )
        return self.env.cr.mogrify(query, params).decode('utf-8')

    def button_view_details(self):
        self.ensure_one()
        filters = self._context.get('filters', {})
        action = self.env['ir.actions.actions']._for_xml_id(
            'stock_account.stock_valuation_layer_action')
        domain = [
            ('product_id', '=', self.product_id.id),
            ('company_id', '=', self.company_id.id),
        ]
        if filters.get('date_from'):
            domain.append(('create_date', '>=', filters.get('date_from')))
        if filters.get('date_to'):
            domain.append(('create_date', '<=', filters.get('date_to')))
        return dict(action, domain=domain, context={**ast.literal_eval(action.get('context')), 'no_recalculate': True, 'no_at_date': True})
