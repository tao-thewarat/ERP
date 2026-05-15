from odoo import models, fields, api


class PurchaseChangeHistoryReport(models.Model):
    _name = "purchase.change.history.report"
    _description = "Purchase Order Change History"
    _auto = False
    _table = "purchase_change_history_report"

    id = fields.Integer(string="id", readonly=True)
    company_id = fields.Many2one("res.company", string="Company", readonly=True)
    order_id = fields.Many2one("purchase.order", string="PO No.", readonly=True)
    field_name = fields.Char(string="Field Name", readonly=True)
    old_value = fields.Char(string="Old Value", readonly=True)
    new_value = fields.Char(string="New Value", readonly=True)
    create_date = fields.Datetime(string="Created On", readonly=True)
    update_date = fields.Datetime(string="Updated On", readonly=True)
    modified_by = fields.Char(string="login", readonly=True)
    partner_id = fields.Many2one("res.partner", string="Modified By", readonly=True)

    def _get_order_ids(self, order_ids):
        if order_ids:
            return tuple(order_ids)
        return ()

    def _get_company_ids(self, company_ids):
        if company_ids:
            return tuple(company_ids)
        return self._get_ids("res.company", [("active", "=", True)])

    def _get_ids(self, model_name, search_domain):
        records = self.env[model_name].search(search_domain)
        return tuple(records.ids) if records else ()

    @property
    def _table_query(self):

        filters = self._context.get("filters", {})
        date_from = filters.get("date_from", "1900-01-01")
        date_to = filters.get("date_to", fields.Date.context_today(self))
        company_ids = self._get_company_ids(filters.get("company_ids"))
        order_ids = self._get_order_ids(filters.get("order_ids"))

        params = (
            company_ids,
            order_ids,
            date_from,
            date_to,
        )

        query = "{} {} {}".format(
            self._select(),
            self._from(),
            self._where(company_ids, order_ids, date_from, date_to),
        )

        query = self.env.cr.mogrify(query, params).decode("utf-8")

        return query

    def _select(self):
        return """
            SELECT 
                mtv.id AS id,
                rc.id AS company_id,
                po.id AS order_id,
                imf.name AS field_name,
                CASE 
                    WHEN mtv.old_value_integer IS NOT NULL THEN CAST(mtv.old_value_integer AS TEXT)
                    WHEN mtv.old_value_char IS NOT NULL THEN mtv.old_value_char
                    WHEN mtv.old_value_text IS NOT NULL THEN mtv.old_value_text
                    WHEN mtv.old_value_datetime IS NOT NULL THEN CAST(mtv.old_value_datetime AS TEXT)
                    WHEN mtv.old_value_float IS NOT NULL THEN CAST(mtv.old_value_float AS TEXT)
                    ELSE 'No old value'
                END AS old_value,
                COALESCE(mtv.new_value_char, mtv.new_value_text, 
                         CAST(mtv.new_value_integer AS TEXT), 
                         CAST(mtv.new_value_float AS TEXT), 
                         CAST(mtv.new_value_datetime AS TEXT)) AS new_value,
                mm.create_date AS create_date,
                mm.write_date AS update_date,
                ru.login AS modified_by,
                ru.partner_id as partner_id
        """

    def _from(self):
        return """
            FROM mail_tracking_value mtv
            JOIN mail_message mm ON mtv.mail_message_id = mm.id
            JOIN res_users ru ON mm.author_id = ru.partner_id
            JOIN purchase_order po ON mm.res_id = po.id
            JOIN ir_model_fields imf ON mtv.field_id = imf.id
            JOIN res_company rc ON po.company_id = rc.id
        """

    def _where(self, company_ids, order_ids, date_from, date_to):
        conditions = [
            "mm.model = 'purchase.order'",
            f"(mm.create_date::date >= '{date_from}' AND mm.create_date::date <= '{date_to}')",
        ]

        if len(company_ids) == 1:
            conditions.append(f"rc.id = {company_ids[0]}")
        else:
            conditions.append(f"rc.id IN {company_ids}")

        if len(order_ids) > 0:
            if len(order_ids) == 1:
                conditions.append(f"po.id = {order_ids[0]}")
            else:
                conditions.append(f"po.id IN {order_ids}")

        return "WHERE " + " AND ".join(conditions)
