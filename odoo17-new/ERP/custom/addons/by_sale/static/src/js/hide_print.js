/** @odoo-module **/

import { ActionMenus } from "@web/search/action_menus/action_menus";
import { patch } from "@web/core/utils/patch";

patch(ActionMenus.prototype, {
    /**
     * กรองรายการ Print โดยเช็คจากสถานะการตั้งค่าใน Server Action
     */
    get printItems() {
        let items = super.printItems;

        // กรองเฉพาะรายการที่ 'Active' หรือมีการผูก Binding ไว้จริงๆ
        // โดยปกติ Odoo จะส่งรายการที่ผูกกับ Model นั้นๆ มาให้
        // แต่ถ้า Server Action ตัวไหนตั้ง Menu Active = NO (Unbind) 
        // เราจะกรองออกโดยใช้คุณสมบัติของ Object item
        
        if (this.props.resModel === "sale.order") {
            items = items.filter(item => {
                // ตรวจสอบว่า item นี้มีสถานะการแสดงผลที่ถูกต้องหรือไม่
                // ใน Odoo 17, item มักจะไม่มีฟิลด์ 'active' ตรงๆ ใน UI 
                // แต่เราสามารถระบุชื่อหรือ XML ID ที่เราต้องการ 'Force Hide' ได้ตามที่คุณตั้งค่าในระบบ
                
                const isManualHidden = !item.active && item.active !== undefined; 
                // หรือระบุเจาะจงรายชื่อที่มักจะเจอปัญหา
                const blackList = ["ใบสั่งขาย (EN)"]; // ใส่ชื่อตามหน้าจอของคุณได้

                return !isManualHidden && !blackList.includes(item.description);
            });
        }

        return items;
    }
});

// import { ActionMenus } from "@web/search/action_menus/action_menus";
// import { patch } from "@web/core/utils/patch";

// patch(ActionMenus.prototype, {
//     get items() {
//         const items = super.items;
//         const resModel = this.props.resModel;

//         // เจาะจงเฉพาะ Sale Order
//         if (resModel === "sale.order") {
//             // ดึงข้อมูล Record ปัจจุบันจาก env model (ใช้ได้ดีในหน้า Form)
//             const rootRecord = this.env.model.root;
//             const state = rootRecord && rootRecord.data ? rootRecord.data.state : false;

//             // 1. จัดการเมนู 'Print'
//             if (items.print) {
//                 items.print = items.print.filter((printItem) => {
//                     // เงื่อนไข: ซ่อน Quotation / Order (sale.action_report_saleorder) 
//                     // ถ้าสถานะเป็น 'cancel'
//                     if (state === 'cancel') {
//                         return false;
//                     }

//                     // เงื่อนไข: ซ่อนรายงานเฉพาะตัวด้วย XML ID
//                     const hideXmlIds = [
//                         'sale_timesheet.report_timesheet_sale_order', // Pro-forma Invoice
//                     ];
//                     if (hideXmlIds.includes(printItem.xml_id)) {
//                         return false;
//                     }

//                     return true;
//                 });
//             }

//             // 2. จัดการเมนู 'Action' (ปุ่มอื่นๆ ในเมนูฟันเฟือง)
//             if (items.action) {
//                 items.action = items.action.filter((actionItem) => {
//                     // ตัวอย่าง: ถ้าสถานะเป็น 'sale' (Confirm แล้ว) ห้ามกด Delete จาก Action Menu
//                     if (state === 'sale' && actionItem.description === 'Delete') {
//                         return false;
//                     }
//                     return true;
//                 });
//             }
//         }

//         return items;
//     },
// });



/** @odoo-module **/

// // import { ActionMenus } from "@web/search/action_menus/action_menus";
// // import { patch } from "@web/core/utils/patch";

// // patch(ActionMenus.prototype, {
// //     /**
// //      * @override
// //      */
// //     get items() {
// //         const items = super.items;
        
// //         // ตรวจสอบโมเดลที่กำลังใช้งาน (เช่น account.move)
// //         if (this.props.resModel === "account.move") {
// //             const reportsToHide = [
// //                 "ใบแจ้งหนี้ | ใบกำกับภาษี", // ชื่อที่ปรากฏในเมนู
// //                 "ใบเพิ่มหนี้",
// //             ];

// //             // กรองรายการในส่วนของ 'print'
// //             if (items.print) {
// //                 items.print = items.print.filter(
// //                     (printItem) => !reportsToHide.includes(printItem.description)
// //                 );
// //             }
// //         }
// //         return items;
// //     },
// // });
