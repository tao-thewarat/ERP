/** @odoo-module **/

import { ActionMenus } from "@web/search/action_menus/action_menus";
import { patch } from "@web/core/utils/patch";



patch(ActionMenus.prototype, {
    /**
     * กรองรายการ Print ในหน้า Invoice/Bill (account.move)
     * แยกตามประเภทเอกสาร (move_type)
     */
get printItems() {
    let items = super.printItems;

    if (this.props.resModel === "account.move") {
        // --- 1. การดึง Record (Unified Path สำหรับ Form และ Tree View) ---
        const record = this.props.record || 
                       (this.env.model?.root?.selection?.length > 0 ? this.env.model.root.selection[0] : this.env.model?.root);

        let isDebitNote = false;
        let moveType = "";

        // --- 2. การดึง Data จาก Record หรือ Context ---
        if (record && record.data) {
            isDebitNote = record.data.is_debit_note === true;
            moveType = record.data.move_type;
        } 
        
        // Fallback เช็คจาก Context (กรณีเพิ่งสร้างจาก action_create_debit_note)
        if (typeof isDebitNote === 'undefined' || isDebitNote === false) {
            isDebitNote = this.props.context?.default_is_debit_note || false;
        }
        if (!moveType) {
            moveType = this.props.context?.default_move_type || (record && record.data?.move_type);
        }

        console.log(`DEBUG: [${moveType}] Is Debit Note: ${isDebitNote}`);

        // --- 3. กำหนด Sequence สำหรับการ Sort (ใส่ ID ของรายงานที่ต้องการเรียง) ---
        const reportSequences = {
            1578: 1, // เช่น ใบกำกับภาษี (Invoice)
            1588: 3, 
            1590: 20, 
            1156: 25, 
            // เพิ่ม ID และลำดับที่ต้องการได้ที่นี่
            1137: 10, // เช่น ใบกำกับภาษี (Bill)
            1588: 15, 
            1590: 20, 
            1696: 25, 

        };

        // --- 4. Logic การ Filter ตามเงื่อนไขทางธุรกิจ ---
        const blackList_invoice = [1137, 1155,1156, 1157, 1821, 1822];   
        const blackList_bill = [1590, 1588, 1578,1156,1155];
        const blackList_dn_invoice = [1699,1698, 1696, 1590, 1588, 1576, 1577, 1578, 1693, 1695, 1577];
        const blackList_cn_invoice = [1699,1698, 1696, 1590, 1694, 1576, 1577, 1578, 1693, 1695, 1577];

        items = items.filter(item => {
            if (moveType === "out_invoice") {
                return isDebitNote ? !blackList_dn_invoice.includes(item.key) : !blackList_invoice.includes(item.key);
            } else if (moveType === "in_invoice") {
                return !blackList_bill.includes(item.key);
            } else if (moveType === "out_refund" || moveType === "in_refund") {
                return !blackList_cn_invoice.includes(item.key);
            }
            return true; 
        });

        // --- 5. การจัดลำดับ (Sort) ---
        // เรียงตาม 1. Sequence (ถ้ามี) 2. ชื่อภาษาไทย
        items = [...items].sort((a, b) => {
            const seqA = reportSequences[a.key] || 999;
            const seqB = reportSequences[b.key] || 999;

            if (seqA !== seqB) {
                return seqA - seqB; // เรียงตามเลขลำดับน้อยไปมาก
            }

            // ถ้า sequence เท่ากัน ให้เรียงตามชื่อภาษาไทย (Locale Thai)
            const descA = a.description || "";
            const descB = b.description || "";
            return descA.localeCompare(descB, 'th', { sensitivity: 'base' });
        });
    }

    return items;
}

// // get printItems() {
// //     let items = super.printItems;

// //     // ตรวจสอบความปลอดภัยเบื้องต้น
// //     if (this.props.resModel === "account.move" && this.env.model && this.env.model.root) {
// //         const root = this.env.model.root;
// //         let isDebitNote = false;
// //         let moveType = "";

// //         // 1. กรณีหน้า Form View (ทำงานเมื่อเปิดดูทีละใบ)
// //         if (root.data) {
// //             isDebitNote = root.data.is_debit_note || false;
// //             moveType = root.data.move_type;
// //         } 
        
// //         // 2. กรณีหน้า Tree View (ทำงานเมื่อติ๊กเลือกรายการ)
// //         // ใช้ root.selection เพื่อดูรายการที่ถูกเลือกในปัจจุบัน
// //         else if (root.selection && root.selection.length > 0) {
// //             // ดึงข้อมูลจาก Record แรกที่เลือก (กรณีเลือกหลายใบ มักจะอิงใบแรก)
// //             const firstSelected = root.selection[0];
// //             isDebitNote = firstSelected.data.is_debit_note || false;
// //             moveType = firstSelected.data.move_type;
// //         }

// //         // 3. Fallback: ถ้าหาจาก Model ไม่เจอ ลองดูจาก Context
// //         if (!moveType) {
// //             moveType = this.props.context?.default_move_type;
// //         }

// //         console.log("DEBUG: Move Type =", moveType);
// //         console.log("DEBUG: Is Debit Note =", isDebitNote);

// //         // --- Logic การ Filter ---

// //         // กำหนดรายการที่จะซ่อน (ID ของรายงาน)
// //         const blackList_invoice = [1694, 1696, 1588, 1576, 1577, 1578];
// //         const blackList_bill = [1693, 1694, 1695, 1577];
// //         const blackList_dn_invoice = [1696, 1588, 1576, 1577, 1578, 1693, 1695];



// //         // // items = items.filter(item => {
// //         // //     if (moveType === "out_invoice" || moveType === "out_refund") {
// //         // //         return isDebitNote ? !blackList_dn_invoice.includes(item.key) : !blackList_invoice.includes(item.key);
// //         // //     }
// //         // //     return true;
// //         // // });

// //         // --- เริ่มการ Filter ---
// //         items = items.filter(item => {
// //             if (moveType === "out_invoice" || moveType === "out_refund") {
// //                 // Logic แยกตามว่าเป็น Debit Note หรือไม่
// //                 if (isDebitNote) {
// //                     return !blackList_dn_invoice.includes(item.key);
// //                 } else {
// //                     return !blackList_invoice.includes(item.key);
// //                 }
// //             } else if (moveType === "in_invoice" || moveType === "in_refund") {
// //                 return !blackList_bill.includes(item.key);
// //             } else {
// //                 // กรณี move_type อื่นๆ (เช่น Journal Entry) ซ่อนทั้งหมดตามต้นฉบับ
// //                 return false;
// //             }
// //         });





// //         // --- Logic การ Sort ---
// //         items = [...items].sort((a, b) => 
// //             (a.description || "").localeCompare((b.description || ""), 'th', { sensitivity: 'base' })
// //         );
// //     }

// //     return items;
// // }

});








