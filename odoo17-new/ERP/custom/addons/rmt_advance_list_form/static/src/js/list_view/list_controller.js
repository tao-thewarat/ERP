/** @odoo-module **/

import { useSetupView } from "@web/views/view_hook";
import {patch} from "@web/core/utils/patch";
import { ListController } from "@web/views/list/list_controller";
import { browser } from "@web/core/browser/browser";

patch(ListController.prototype, {
    setup() {
        super.setup();
        let self = this;
        const strTableColumn = browser.localStorage.getItem('odoo_table_column_width')
        let tableColumns = strTableColumn ? JSON.parse(strTableColumn) : {}
        useSetupView({
            rootRef: this.rootRef,
            beforeLeave: async () => {
                const table = document.querySelector('.o_list_table')
                if (table == null)
                    return
                const headers = [...table.querySelectorAll("thead th:not(.o_list_actions_header)")];
                let columnWidth = {};
                headers.forEach((th, index) => {
                    const field_name = th.getAttribute('data-name')
                    const field = self.props.fields[field_name];
                    if (field)
                        columnWidth[field_name] = th.style.width;
                })
                const searchParams = new URLSearchParams(window.location.hash.replace('#', ''));
                const action = searchParams.get('action');
                const prop = `${self.props.resModel}.${action}`;
                tableColumns[prop] = columnWidth;
                browser.localStorage.setItem('odoo_table_column_width', JSON.stringify(tableColumns));
            }
        })
    }
})