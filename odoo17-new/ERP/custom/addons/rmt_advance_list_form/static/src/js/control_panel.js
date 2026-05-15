/** @odoo-module **/

import { ControlPanel } from "@web/search/control_panel/control_panel";
import {patch} from "@web/core/utils/patch";
import { onMounted } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { useService } from "@web/core/utils/hooks";
import {_t} from "@web/core/l10n/translation";

patch(ControlPanel.prototype, {
    setup(){
        super.setup()
        this.notificationService = useService("notification");
        onMounted(() => {
            setTimeout(()=> {
                this.configKey = this._getKey()
                let data = this._getConfigData('odoo_split_view')
                if (data[this.configKey]) {
                    $("body").removeClass('tree_form_split_view').addClass('tree_form_split_view')
                    $(".btn-split-view").removeClass('active').addClass('active')
                }else {
                    $("body").removeClass('tree_form_split_view');
                    $(".btn-split-view").removeClass('active')
                }
            }, 500);
        });
    },
    showSplitView() {
        return this.env.config?.viewType == 'kanban' || this.env.config?.viewType == 'list';
    },
    onSplitViewClicked() {
        $(".btn-split-close").trigger("mouseenter").trigger("click");
        $("body").toggleClass("tree_form_split_view");
        $(".btn-split-view").toggleClass("active");
        const isActive = $(".btn-split-view").hasClass('active')
        let data = this._getConfigData('odoo_split_view')
        data[this.configKey] = isActive
        browser.localStorage.setItem('odoo_split_view', JSON.stringify(data))
        this.notificationService.add(_t(`Split View ${isActive ? 'activated' : 'deactivated'}`),{ type: "info" });
    },
    _getKey(){
        const searchParams = new URLSearchParams(window.location.hash.replace('#', ''));
        let action = searchParams.get('action');
        let model = searchParams.get('model');
        if (model == null || action == null) {
            if (window.sessionStorage.current_action) {
                const currAction = JSON.parse(window.sessionStorage.current_action)
                action = currAction['id'];
                model = currAction['res_model']
            }
        }
        const prop = `${model}.${action}`;
        return prop
    },
    _getConfigData(config_id) {
        let sData = browser.localStorage.getItem(config_id);
        return sData ? JSON.parse(sData) : {}
    },

})