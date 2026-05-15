
/** @odoo-module */

import {DateTimeField} from "@web/views/fields/datetime/datetime_field";
import { useState } from "@odoo/owl";
import { useDateTimePicker } from "@web/core/datetime/datetime_hook";
import { areDatesEqual } from "@web/core/l10n/dates";
const {DateTime} = luxon;
export class DateTimePickerAdvanced extends DateTimeField {

    setup() {
        const getPickerProps = () => {
            const pickerProps = {
                type: 'datetime',
            };
            if (this.props.maxDate) {
                pickerProps.maxDate = this.parseLimitDate(this.props.maxDate);
            }
            if (this.props.minDate) {
                pickerProps.minDate = this.parseLimitDate(this.props.minDate);
            }
            if (!isNaN(this.props.rounding)) {
                pickerProps.rounding = this.props.rounding;
            }
            return pickerProps;
        };

        const dateTimePicker = useDateTimePicker({
            target: "root",
            get pickerProps() {
                return getPickerProps();
            },
            onApply: () => {
                this.props.value = this.state.value
                this.props.onDateTimeChanged(this.state.value, this.props.column);
            },
        });
        // Subscribes to changes made on the picker state
        this.state = useState(dateTimePicker.state);
        this.openPicker = dateTimePicker.open;
    }
    onInput() {}
}
DateTimePickerAdvanced.props = {
    ...DateTimeField.props,
    inputId: { type: String, optional: true },
    name: { type: String, optional: true },
    record: { type: Object, optional: true },
    onDateTimeChanged: { type: Function, optional: true },
    column: {}
};