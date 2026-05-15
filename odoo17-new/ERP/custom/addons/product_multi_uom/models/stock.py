from odoo import api, fields, models , _

class UoM(models.Model):
    _inherit = 'uom.uom'

    def _compute_quantity(self, qty, to_unit, round=True, rounding_method='UP', raise_if_failure=True):
        """ 
        Override เพื่อปิดการ Raise UserError กรณี Category ต่างกัน 
        """
        if not self or not qty:
            return qty
        self.ensure_one()

        # เช็คว่าถ้า Category ต่างกัน (จุดที่คุณส่ง Error มา)
        if self != to_unit and self.category_id.id != to_unit.category_id.id:
            if raise_if_failure:
                # บังคับให้เป็น False เพื่อไม่ให้มันเข้า Loop การ Raise Error
                # และให้มัน return qty (ค่าเดิม) กลับไปแทน
                return qty 
            else:
                return qty

        # ถ้า Category เดียวกัน ให้กลับไปทำงานตามปกติของ Odoo
        return super(UoM, self)._compute_quantity(qty, to_unit, round=round, rounding_method=rounding_method, raise_if_failure=raise_if_failure)

class StockRule(models.Model):
    _inherit = 'stock.rule'

    def _get_stock_move_values(self, product_id, product_qty, product_uom, location_id, name, origin, company_id, values):
        """รับค่าจาก Procurement values มาใส่ใน Stock Move"""
        res = super(StockRule, self)._get_stock_move_values(
            product_id, product_qty, product_uom, location_id, name, origin, company_id, values)
        
        if values.get('secondary_product_uom_id'):
            res['secondary_product_uom_id'] = values.get('secondary_product_uom_id')
        if values.get('secondary_product_uom_qty'):
            res['secondary_product_uom_qty'] = values.get('secondary_product_uom_qty')
        if values.get('ratio'):
            res['ratio'] = values.get('ratio')   
        # ดึงค่าที่เราฝากมาจาก Sale Line (sale_line_description)
        if values.get('sale_line_description'):
            res['description_picking'] = values.get('sale_line_description')


        return res
    
class Stock(models.Model):
    _inherit = 'stock.move'

    def _key_assign_all(self):
        """ทำให้ระบบแยกบรรทัดถ้า Description ต่างกัน"""
        res = super()._key_assign_all()
        return res + (self.description_picking,)



    def _check_uom(self):
        # Override เพื่อไม่ให้ Raise ValidationError เรื่อง UoM Category
        return True
    # เพิ่ม store=True เพื่อให้ Domain ทำงานใน List View ได้เสถียรขึ้น
    # # secondary_uom_ids = fields.Many2many(
    # #     'uom.uom', 
    # #     string="Secondary UoMs",
    # #     compute='_compute_secondary_uom_ids',
    # #     store=True,  # สำคัญมากสำหรับการทำ Domain ใน Tree View
    # #     help="Technical field to store available secondary UoMs"
    # # )


    # # secondary_product_uom_id = fields.Many2one(
    # #     'uom.uom', 
    # #     string='Secondary UoM',
    # #     compute='_compute_secondary_product_uom', 
    # #     store=True, 
    # #     readonly=False,
    # #     domain="[('id', 'in', secondary_uom_ids)]"
    # # )
    # # secondary_product_uom_qty = fields.Float(
    # #     string='Secondary Quantity',
    # #     digits='Product Unit of Measure',
    # #     default=0.0
    # # )
    # # is_secondary_readonly = fields.Boolean(
    # #     string="Is Secondary UoM Active",
    # #     compute='_compute_is_secondary_readonly'
    # # )


    # --- Compute Methods ---
    
    quantity = fields.Float(compute="_compute_product_qty", store=True, readonly=False)
    secondary_uom_ids = fields.Many2many(
        'uom.uom', 
        string="Secondary Uom Ids",
        compute='_compute_secondary_product_uom',
        store=False,   # ใช้ True หากต้องการให้ค้นหา (Search) ได้ หรือ False หากต้องการประหยัดพื้นที่ DB
        readonly=False
    )

    secondary_product_uom_id = fields.Many2one(
        'uom.uom', string='Secondary UoM',
        help="Select the Secondary Uom",
        domain="[('id', 'in', secondary_uom_ids)]")

    secondary_product_uom_qty = fields.Float(
        string='Secondary Quantity',
        digits='Product Unit of Measure',
        default=0.0
    )
    is_secondary_readonly = fields.Boolean(
        string="Is Secondary UoM Active",
        compute='_compute_is_secondary_readonly'
    )

    ratio = fields.Float(
        string='Ratio',
        compute="_compute_ratio_qty", store=True, readonly=False,
        help="Choose the ratio with the base Unit of Measure.",
        default=1.0 ,
        digits=(16, 4)  
    )

    # --- Compute Methods ---

















    @api.depends('product_id')
    def _compute_secondary_product_uom(self):
        """Compute the available secondary uoms in real-time"""
        for rec in self:
            # ดึงข้อมูลจาก Product Template
            product_tmpl = rec.product_id.product_tmpl_id
            
            # 1. ตรวจสอบว่าสินค้าต้องใช้ Secondary UoM หรือไม่
            if product_tmpl and product_tmpl.is_need_secondary_uom:
                # ดึงรายการ uom_id ทั้งหมดจาก secondary_uom_ids ของสินค้า
                all_secondary_uoms = product_tmpl.secondary_uom_ids.mapped('secondary_uom_id')
                
                # Assign ค่าตรงๆ (ไม่ต้องใช้ write)
                rec.secondary_uom_ids = [(6, 0, all_secondary_uoms.ids)]
                
            else:
                # ถ้าไม่เข้าเงื่อนไข ให้ล้างค่าว่าง
                rec.secondary_uom_ids = [(5, 0, 0)]


    @api.depends('is_secondary_readonly',  'secondary_product_uom_id', 'product_id')
    def _compute_ratio_qty(self):
        for line in self:
            if line.is_secondary_readonly and line.product_id and line.secondary_product_uom_id:
                # หา Ratio จาก Template
                secondary_line = line.product_id.secondary_uom_ids.filtered(
                    lambda l: l.secondary_uom_id == line.secondary_product_uom_id
                )
                if secondary_line:
                    line.ratio  =  secondary_line[0].secondary_uom_ratio or 1.0
                    continue # ข้ามไปบรรทัดถัดไปเลย
            line.ratio  = 1.0

    @api.depends('is_secondary_readonly', 'secondary_product_uom_qty', 'secondary_product_uom_id', 'product_id','ratio')
    def _compute_product_qty(self):
        for line in self:
            if line.is_secondary_readonly and line.product_id and line.secondary_product_uom_id:
                # หา Ratio จาก Template
                secondary_line = line.product_id.secondary_uom_ids.filtered(
                    lambda l: l.secondary_uom_id == line.secondary_product_uom_id
                )
                if secondary_line:
                    ratio = line.ratio or  secondary_line[0].secondary_uom_ratio
                    # line.ratio = ratio
                    line.quantity = line.secondary_product_uom_qty * ratio
                    continue # ข้ามไปบรรทัดถัดไปเลย
            
            # ถ้าไม่ใช่โหมด Secondary หรือไม่เจอ Ratio ให้ใช้ค่าเดิมหรือ Logic มาตรฐาน
            line.quantity = line.secondary_product_uom_qty




    @api.depends('product_id', 'product_id.is_need_secondary_uom')
    def _compute_is_secondary_readonly(self):
        """ ตรวจสอบว่าสินค้าจำเป็นต้องใช้ Secondary UoM หรือไม่ """
        for line in self:
            product_template_id = line.product_id.product_tmpl_id
            line.is_secondary_readonly = product_template_id.is_need_secondary_uom







