/** @odoo-module **/
import {patch} from "@web/core/utils/patch";
import { useService } from "@web/core/utils/hooks";
import { FormController } from "@web/views/form/form_controller";
import { _t } from "@web/core/l10n/translation";
import { Component, useRef, onMounted } from "@odoo/owl"
import { ACTIONS_GROUP_NUMBER, STATIC_ACTIONS_GROUP_NUMBER } from "@web/search/action_menus/action_menus";
import { ActionMenus } from "@web/search/action_menus/action_menus";
import {getKey, getConfig, setConfig, getBoolValueFromXMLArch, getIntValueFromXMLArch} from "./utils"


export class AutoSaveAction extends Component {
    setup() {
        this.rootRef = useRef("root");
        onMounted(this.onMounted)
    }

    onMounted() {
        const input = this.rootRef.el.querySelector("input");
        input.checked = this.props.checked
    }

    onClick(ev) {
        ev.stopPropagation();
        const input = this.rootRef.el.querySelector("input");
        input.focus();
        this.props.formController.toggleAutoSave(input.checked)
        this.props.checked = input.checked
    }

}
AutoSaveAction.template = "rmt.AutoSaveActionItem"

patch(ActionMenus.prototype, {
    async getActionItems(props) {
        return (props.items.action || []).map((action) => {
            if (action.callback) {
                return Object.assign(
                    { key: `action-${action.description}`, groupNumber: ACTIONS_GROUP_NUMBER },
                    action
                );
            } else {
                if (action.Component)
                    return action
                return {
                    action,
                    description: action.name,
                    key: action.id,
                    groupNumber: action.groupNumber || ACTIONS_GROUP_NUMBER,
                };
            }
        });
    }
})

patch(FormController.prototype, {
    setup() {
        super.setup()
        this.configKey = getKey(this.props.resModel)
        this.notificationService = useService("notification");
        onMounted(this.onMounted)
    },
    getStaticActionMenuItems() {
        let actions = super.getStaticActionMenuItems();
        actions['auto_save'] = {
            key: "autosaveComponent",
            Component: AutoSaveAction,
            groupNumber: STATIC_ACTIONS_GROUP_NUMBER,
            props: {formController: this, checked: getConfig(this.configKey, 'odoo_autosave_form')}
        }
        return actions;
    },
    onMounted() {
        this._checkSplitView();
        this._setupAutosave();
    },
    _checkSplitView() {
        let splitViewValue = getBoolValueFromXMLArch(this.archInfo, 'split_view', false);
        const value = getConfig(this.configKey, 'odoo_split_view')
        if (value != splitViewValue && !value)
            setConfig(this.configKey, 'odoo_split_view', splitViewValue)
    },
    _setupAutosave() {
        this.autoSave = getConfig(this.configKey, 'odoo_autosave_form')
        let autoSave = getBoolValueFromXMLArch(this.archInfo, 'auto_save', this.autoSave)
        let interval = getIntValueFromXMLArch(this.archInfo, 'auto_save_interval', 30) * 1000
        if (autoSave)
            this.intervalID = setInterval(()=> {
                this._performAutoSave();
            }, interval)
    },
    toggleAutoSave(autoSave) {
        if (this.intervalID == null && autoSave) {
            const interval = getIntValueFromXMLArch(this.archInfo, 'auto_save_interval', 30) * 1000
            this.intervalID = setInterval(()=> {
                this._performAutoSave();
            }, interval)
        }
        else if (this.intervalID && !autoSave) {
            clearInterval(this.intervalID);
        }
        this.autoSave = autoSave
        setConfig(this.configKey, 'odoo_autosave_form', autoSave)
        this.notificationService.add(_t(`Auto Save Form ${autoSave ? 'Activated': 'Deactivated'}`),{ type: "info" });
    },
    async beforeLeave() {
        super.beforeLeave()
        if (this.intervalID)
            clearInterval(this.intervalID);
    },
    async beforeUnload() {
        super.beforeUnload()
        if (this.intervalID)
            clearInterval(this.intervalID);
    },
    async _performAutoSave() {
        if (this.model.root == null)
            return;
        await this.model._askChanges();
        if (this.model.root.dirty) {
            const result = await this.model.root.save({
                stayInEdition: true,
                useSaveErrorDialog: true,
            });
            if (!result)
                this.notificationService.add(_t("Form Auto Save Failed"),{ type: "warning" });
            else
                this.notificationService.add(_t("Form Auto Saved"),{ type: "info" });
        }
    }
});

FormController.defaultProps = {
    ...FormController.defaultProps,
    intervalID: false
};

FormController.components = {
    ...FormController.components,
    AutoSaveAction,
}
