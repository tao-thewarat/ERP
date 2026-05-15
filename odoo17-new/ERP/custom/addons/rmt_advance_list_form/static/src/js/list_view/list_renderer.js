/** @odoo-module **/
import {DatePickerAdvanced} from "@rmt_advance_list_form/js/widgets/datepicker_advanced";
import {DateTimePickerAdvanced} from "@rmt_advance_list_form/js/widgets/datetimepicker_advanced";
import { ListRenderer } from "@web/views/list/list_renderer";
import { StaticList } from "@web/model/relational_model/static_list";
import { DynamicRecordList } from "@web/model/relational_model/dynamic_record_list";
import { DynamicGroupList } from "@web/model/relational_model/dynamic_group_list";
import {patch} from "@web/core/utils/patch";
import {_lt} from "@web/core/l10n/translation";
import {getActiveHotkey} from "@web/core/hotkeys/hotkey_service";
import {getConfig, setConfig, getConfigData, setConfigData, getKey} from "../utils"
import {useState, onWillUpdateProps} from "@odoo/owl"

const FIELD_TYPES = {
    binary: "binary",
    boolean: "boolean",
    char: "char",
    date: "date",
    datetime: "datetime",
    float: "number",
    id: "id",
    integer: "number",
    html: "char",
    many2many: "char",
    many2one: "char",
    monetary: "number",
    one2many: "char",
    text: "char",
    selection: "selection",
};
const FIELD_OPERATORS = {
    binary: [{
        symbol: "!=",
        description: _lt("is set"),
        value: false
    }, {
        symbol: "=",
        description: _lt("is not set"),
        value: false
    }, ],
    boolean: [{
        symbol: "=",
        description: _lt("is Yes"),
        value: true
    }, {
        symbol: "!=",
        description: _lt("is No"),
        value: true
    }, ],
    char: [{
        symbol: "ilike",
        description: _lt("contains")
    }, {
        symbol: "not ilike",
        description: _lt("doesn't contain")
    }, {
        symbol: "=",
        description: _lt("is equal to")
    }, {
        symbol: "!=",
        description: _lt("is not equal to")
    }, {
        symbol: "!=",
        description: _lt("is set"),
        value: false
    }, {
        symbol: "=",
        description: _lt("is not set"),
        value: false
    }, ],
    date: [{
        symbol: "=",
        description: _lt("is equal to")
    }, {
        symbol: "!=",
        description: _lt("is not equal to")
    }, {
        symbol: ">",
        description: _lt("is after")
    }, {
        symbol: "<",
        description: _lt("is before")
    }, {
        symbol: ">=",
        description: _lt("is after or equal to")
    }, {
        symbol: "<=",
        description: _lt("is before or equal to")
    }, {
        symbol: "between",
        description: _lt("is between")
    }, {
        symbol: "!=",
        description: _lt("is set"),
        value: false
    }, {
        symbol: "=",
        description: _lt("is not set"),
        value: false
    }, ],
    datetime: [{
        symbol: "=",
        description: _lt("is equal to")
    }, {
        symbol: "!=",
        description: _lt("is not equal to")
    }, {
        symbol: ">",
        description: _lt("is after")
    }, {
        symbol: "<",
        description: _lt("is before")
    }, {
        symbol: ">=",
        description: _lt("is after or equal to")
    }, {
        symbol: "<=",
        description: _lt("is before or equal to")
    }, {
        symbol: "between",
        description: _lt("is between")
    }, {
        symbol: "!=",
        description: _lt("is set"),
        value: false
    }, {
        symbol: "=",
        description: _lt("is not set"),
        value: false
    }, ],
    id: [{
        symbol: "=",
        description: _lt("is")
    }],
    number: [{
        symbol: "=",
        description: _lt("is equal to")
    }, {
        symbol: "!=",
        description: _lt("is not equal to")
    }, {
        symbol: ">",
        description: _lt("greater than")
    }, {
        symbol: "<",
        description: _lt("less than")
    }, {
        symbol: ">=",
        description: _lt("greater than or equal to")
    }, {
        symbol: "<=",
        description: _lt("less than or equal to")
    }, {
        symbol: "!=",
        description: _lt("is set"),
        value: false
    }, {
        symbol: "=",
        description: _lt("is not set"),
        value: false
    }, ],
    selection: [{
        symbol: "=",
        description: _lt("is")
    }, {
        symbol: "!=",
        description: _lt("is not")
    }, {
        symbol: "!=",
        description: _lt("is set"),
        value: false
    }, {
        symbol: "=",
        description: _lt("is not set"),
        value: false
    }, ],
};

patch(DynamicRecordList.prototype, {
    async sortByDirection(fieldName, asc) {
        return this.model.mutex.exec(() => {
            let orderBy = [...this.orderBy];
            if (orderBy.length && orderBy[0].name === fieldName) {
                orderBy[0] = { name: orderBy[0].name, asc: asc };
            } else {
                orderBy = orderBy.filter((o) => o.name !== fieldName);
                orderBy.unshift({
                    name: fieldName,
                    asc: asc,
                });
            }
            return this._load(this.offset, this.limit, orderBy, this.domain);
        });
    },
    async removeSort(fieldName) {
        return this.model.mutex.exec(() => {
            let orderBy = this.orderBy.filter((o) => {
                o.name === fieldName
            });
            return this._load(this.offset, this.limit, orderBy, this.domain);
        });
    }
});

patch(DynamicGroupList.prototype, {
    async sortByDirection(fieldName, asc) {
        return this.model.mutex.exec(() => {
            let orderBy = [...this.orderBy];
            if (orderBy.length && orderBy[0].name === fieldName) {
                orderBy[0] = { name: orderBy[0].name, asc: asc };
            } else {
                orderBy = orderBy.filter((o) => o.name !== fieldName);
                orderBy.unshift({
                    name: fieldName,
                    asc: asc,
                });
            }
            return this._load(this.offset, this.limit, orderBy, this.domain);
        });
    },
    async removeSort(fieldName) {
        return this.model.mutex.exec(() => {
            let orderBy = this.orderBy.filter((o) => {
                o.name === fieldName
            });
            return this._load(this.offset, this.limit, orderBy, this.domain);
        });
    }
});

patch(ListRenderer.prototype, {

    setup() {
        super.setup()
        const activeColumns = this.getActiveColumns(this.props.list)
        this.state = useState({
            columns: activeColumns,
            groupColumnHeaders: this.getGroupColumnHeaders(activeColumns),
            columnHeaders: this.getColumnHeaders(activeColumns)
        });
        onWillUpdateProps((nextProps) => {
            this.allColumns = this.processAllColumn(nextProps.archInfo.columns, nextProps.list);
            this.state.columns = this.getActiveColumns(nextProps.list);
            this.state.groupColumnHeaders = this.getGroupColumnHeaders(this.state.columns);
            this.state.columnHeaders = this.getColumnHeaders(this.state.columns);
        });
    },

    getGroupColumnHeaders(columns) {
        let groupColumnHeaders = []
        let colProcessed = []
        columns.forEach((col) => {
            col.isParent = false
            if (col.options && col.options.hasOwnProperty('groupHeader')) {
                const field = colProcessed.find(field => field.label === col.options.groupHeader);
                if (!field) {
                    let groupCol = {
                        id: `${col.id}_${col.options.groupHeader.replace(' ', '').toLowerCase()}`,
                        classNames: col.classNames,
                        type: "group_header",
                        hasLabel: true,
                        label: col.options.groupHeader,
                        name: col.name,
                        sortable: false,
                        attrs: {},
                        colSpan: 1,
                        isParent: true
                    }
                    groupColumnHeaders.push(groupCol)
                    colProcessed.push(groupCol)
                }
                else
                    field.colSpan = field.colSpan + 1
            }
            else {
                col.colSpan = 1
                groupColumnHeaders.push(col)
            }
        })
        return groupColumnHeaders
    },
    getColumnHeaders(columns) {
        let columnHeaders = []
        columns.forEach((col) => {
            if (col.options && col.options.hasOwnProperty('groupHeader')) {
                col.parent = `${col.options.groupHeader.replace(' ', '').toLowerCase()}`
                columnHeaders.push(col)
            }
        })
        return columnHeaders
    },
    freezeColumnWidths() {
        const table = this.tableRef.el;
        if (table == null) {
            return
        }
        const headers = [...table.querySelectorAll("thead th:not(.o_list_actions_header)")];
        const footers = [...table.querySelectorAll("tfoot td")];

        this._setupColumnWidth(table, headers)
        this._setupFreezeColumn(table, headers, footers)


    },
    _setupColumnWidth(table, headers) {
        if (!this.keepColumnWidths) {
            this.columnWidths = null;
        }
        if (!this.columnWidths || !this.columnWidths.length) {
            table.style.tableLayout = "auto";
            headers.forEach((th) => {
                th.style.width = null;
                th.style.maxWidth = null;
            });

            this.setDefaultColumnWidths();

            this.columnWidths = this.computeColumnWidthsFromContent();
            table.style.tableLayout = "fixed";
        }
        headers.forEach((th, index) => {
            const field_name = th.getAttribute('data-name')
            const field = this.allColumns.find(field => field.name === field_name);
            const columnWidth = getConfig(getKey(this.props.list.resModel), 'odoo_table_column_width')
            if (columnWidth){
                let width = columnWidth[field_name];
                if (width) {
                    th.style.width = width;
                    th.style.maxWidth = null;
                }
            }
            if (field && field.rawAttrs && field.rawAttrs.x_width && !th.style.width) {
                th.style.width = field.rawAttrs.x_width;
                th.style.maxWidth = null
            }
            if (field && field.rawAttrs && field.rawAttrs.width && !th.style.width) {
                th.style.width = field.rawAttrs.width;
                th.style.maxWidth = null
            }
            if (!th.style.width) {
                th.style.width = `${Math.floor(this.columnWidths[index])}px`;
            }
        });
    },
    _setupFreezeColumn(table, headers, footers) {
        const freezeColumns = this.allColumns.filter(field => field.options && field.options.hasOwnProperty('freeze'));
        freezeColumns.forEach((field) => {
            if (field.options.freeze == 'left')
                this.leftFreezeColumn = field
            if (field.options.freeze == 'right' && !this.rightFreezeColumn)
                this.rightFreezeColumn = field
        })
        this._loadFreezeColumn()
        let output = this._freezeHeaders(headers)
        this._freezeRows(table, this.leftFreezeColumn, this.rightFreezeColumn)
        this._freezeFooters(footers, output.indexFreezeL, output.indexFreezeR, output.freezeColumnW)
    },
    _freezeHeaders(headers) {
        let letgo = false;
        let rightfound = false;
        let leftSize = 0;
        let leftSizeParent = 0;
        let rightFreezeColumns = []
        let rightFreezeColumnsWidths = []
        let freezeColumnW = []
        let indexFreezeL = -1;
        let indexFreezeR = -1;
        let parentIds = []
        headers.forEach((th, index) => {
            const field_name = th.getAttribute('data-name')
            const field = this.allColumns.find(field => field.name === field_name);
            if (this.leftFreezeColumn && !letgo) {
                if (field && field.name === this.leftFreezeColumn.name) {
                    th.style.setProperty('box-shadow', '#ccc -2px 0 2px -2px inset')
                    letgo = true;
                    indexFreezeL = index;
                }
                if (!field && field_name)
                    parentIds.push({id: field_name.split('_')[2], offset: leftSize})
                th.style.setProperty("position", "sticky", "important");
                th.style.left = `${leftSize}px`;
                th.style.zIndex = 2;
                leftSize += th.offsetWidth
                th.style.backgroundColor = 'var(--ListRenderer-thead-bg-color)'
            }
            const parent_name = th.getAttribute('data-parent')
            if (parent_name) {
                const parent = parentIds.find((parent) => parent.id == parent_name)
                if (parent) {
                    if (leftSizeParent == 0)
                        leftSizeParent = parent.offset
                    th.style.setProperty("position", "sticky", "important");
                    th.style.left = `${leftSizeParent}px`;
                    th.style.zIndex = 2;
                    th.style.backgroundColor = 'var(--ListRenderer-thead-bg-color)'
                    leftSizeParent += th.offsetWidth
                }
            }
            if (this.rightFreezeColumn && field && field.name === this.rightFreezeColumn.name) {
                th.style.setProperty('box-shadow', '#ccc 2px 0 2px -2px inset')
                rightfound = true
            }
            if (rightfound) {
                th.style.setProperty("position", "sticky", "important");
                th.style.zIndex = 2;
                th.style.backgroundColor = 'var(--ListRenderer-thead-bg-color)'
                rightFreezeColumns.push(th)
                rightFreezeColumnsWidths.push(th.offsetWidth)
                if (indexFreezeR == -1)
                    indexFreezeR = index;
            }
        });
        rightFreezeColumns.forEach((th) => {
            th.style.right = `${rightFreezeColumnsWidths.reduce((pv, cv) => pv + cv, 0) - th.offsetWidth}px`;
            freezeColumnW.push(rightFreezeColumnsWidths.shift())
        })
        return { freezeColumnW, indexFreezeL, indexFreezeR};
    },
    _freezeRows(table, leftFreezeColumn, rightFreezeColumn) {
        if (leftFreezeColumn || rightFreezeColumn) {
            const rows = [...table.querySelectorAll("tr.o_data_row")]
            rows.forEach((tr, index) => {
                let checkbox = [...tr.querySelectorAll("td.o_list_record_selector")];
                let columns = checkbox.concat([...tr.querySelectorAll(".o_data_cell")]);
                let letgo = false;
                let leftSize = 0;
                let rightFreezeColumns = []
                let rightFreezeColumnsWidths = []
                let rightfound = false;
                columns.forEach((td, index) => {
                    const field_name = td.getAttribute('name')
                    const field = this.allColumns.find(field => field.name === field_name);
                    if (leftFreezeColumn && !letgo) {
                        td.style.setProperty("position", "sticky", "important");
                        td.style.left = `${leftSize}px`;
                        td.style.backgroundColor = 'var(--ListRenderer-thead-bg-color)'
                        td.style.zIndex = 1;
                        leftSize += td.offsetWidth;
                        if (field && field.name === leftFreezeColumn.name) {
                            td.style.setProperty('box-shadow', '#ccc -2px 0 2px -2px inset')
                            letgo = true;
                        }
                    }
                    if (rightFreezeColumn && field && field.name === rightFreezeColumn.name) {
                        td.style.setProperty('box-shadow', '#ccc 2px 0 2px -2px inset')
                        rightfound = true
                    }
                    if (rightfound) {
                        td.style.setProperty("position", "sticky", "important");
                        td.style.backgroundColor = 'var(--ListRenderer-thead-bg-color)'
                        rightFreezeColumns.push(td)
                        rightFreezeColumnsWidths.push(td.offsetWidth)
                    }
                });
                rightFreezeColumns.forEach((td) => {
                    td.style.right = `${rightFreezeColumnsWidths.reduce((pv, cv) => pv + cv, 0) - td.offsetWidth}px`;
                    rightFreezeColumnsWidths.shift()
                })
            })
        }
    },
    _freezeFooters(footers, indexFreezeL, indexFreezeR, freezeColumnW) {
        let leftSize = 0;
        footers.forEach((tr, index) => {
            if (index <= indexFreezeL) {
                tr.style.setProperty("position", "sticky", "important");
                tr.style.left = `${leftSize}px`;
                tr.style.zIndex = 1;
                tr.style.backgroundColor = 'var(--ListRenderer-thead-bg-color)'
                leftSize += tr.offsetWidth
            }
            if (index == indexFreezeL) {
                tr.style.setProperty('box-shadow', '#ccc -2px 0 2px -2px inset')
            }
            if (index == indexFreezeR) {
                tr.style.setProperty('box-shadow', '#ccc 2px 0 2px -2px inset')
            }
            if (index >= indexFreezeR) {
                tr.style.setProperty("position", "sticky", "important");
                tr.style.zIndex = 1;
                tr.style.backgroundColor = 'var(--ListRenderer-thead-bg-color)'
                tr.style.right = `${freezeColumnW.reduce((pv, cv) => pv + cv, 0) - tr.offsetWidth}px`;
                freezeColumnW.shift()
            }
        });
    },
    isOperatorAvailable(record, column) {
        return !['char', 'many2one', 'one2many', 'selection'].includes(record.fields[column.name].type)
    },
    getSelectedCellValue(record, column){
        const type = record.fields[column.name].type;
        let value;
        if (type == "many2one") {
            value = record.data[column.name][1]
        }
        else if (type == "datetime") {
            value = record.data[column.name].toUTC().toFormat('yyyy-MM-dd HH:mm:ss')
        }
        else if (type == "date") {
            value = record.data[column.name].toUTC().toFormat('yyyy-MM-dd')
        }
        else {
            value = record.data[column.name]
        }
        return value;
    },
    onFilterColumn(record, column, ev, operator) {
        ev.preventDefault();
        ev.stopPropagation();
        const searchModel = this.env.searchModel;
        if (column.searchGroupId) {
            searchModel.deactivateGroup(column.searchGroupId);
        }
        const type = record.fields[column.name].type;
        let value = this.getSelectedCellValue(record, column);
        let valueString;
        if (type == "many2one") {
            value = record.data[column.name][0]
            valueString = `'${record.data[column.name][1]}'`
        } else {
            valueString = `'${value}'`
        }
        const descriptionArray = [column.string, operator, valueString]
        const domains = [[column.name == 'display_name' ? 'name' : column.name, operator, value]]
        const preFilter = [{
            description: descriptionArray.join(" "),
            domain: domains,
            type: 'filter',
        }]
        column.searchGroupId = searchModel.nextGroupId;
        searchModel.createNewFilters(preFilter);
    },
    get canShowAdvanceSearch() {
        const value = this.props.list instanceof StaticList;
        return value ? false : true
    },
    set canShowAdvanceSearch(value) {},
    getSelectOptions(column) {
        const {type} = this.fields[column.name];
        return FIELD_OPERATORS[FIELD_TYPES[type]];
    },
    isDateColumn(column) {
        const {type} = this.fields[column.name];
        return ["date"].includes(type);
    },
    isDatetimeColumn(column) {
        const {type} = this.fields[column.name];
        return ["datetime"].includes(type);
    },
    isSearchable(column) {
        const name = column.name == 'display_name' ? 'name' : column.name;
        const {searchable} = this.fields[name];
        return searchable;
    },
    getSelectionOptions(column) {
        const {type} = this.fields[column.name];
        const is_selection = ["selection"].includes(type);
        let select_options = undefined;
        if (is_selection) {
            select_options = this.fields[column.name].selection
        }
        return select_options;
    },
    stopPropagation(ev) {
        ev.preventDefault();
        ev.stopPropagation();
    },
    onchangeDatetimeFrom: function(date_value, column) {
        if (!date_value)
            return
        column.date_start = date_value;
        var domains = []
        if (!this.editable) {
            if (column.date_start) {
                var field_name = column.name;
                var value = date_value.toISODate('YYYY-MM-DD');
                domains.push([field_name, '>=', value]);
            }
            if (column.date_end) {
                var field_name = column.name;
                var value = column.date_end.toISODate('YYYY-MM-DD');
                domains.push([field_name, '<=', value]);
            }
            if (domains.length > 1)
                this.do_advance_search(column, domains);
        }
    },
    onchangeDatetimeTo: function(date_value, column) {
        if (!date_value)
            return
        column.date_end = date_value;
        var domains = []
        if (!this.editable) {
            if (column.date_start) {
                var field_name = column.name;
                var value = column.date_start.toISODate('YYYY-MM-DD');
                domains.push([field_name, '>=', value]);
            }
            if (column.date_end) {
                var field_name = column.name;
                var value = date_value.toISODate('YYYY-MM-DD');
                domains.push([field_name, '<=', value]);
            }
            if (domains.length > 1)
                this.do_advance_search(column, domains);
        }
    },
    onchangeDatetime: function(date_value, column) {
        if (!date_value)
            return
        const selected_operator = $('.o_input.operator-search.adv_input')
        const selectedValue = selected_operator && selected_operator.val()
        let domains = [];

        let field_name = column.name;
        let value = date_value.toISODate('YYYY-MM-DD');
        domains.push([field_name, selectedValue, value]);
        this.do_advance_search(column, domains);
    },
    _onKeyDownSearch: function(e) {
        const hotkey = getActiveHotkey(e);
        var self = this;
        if (!this.editable) {
            switch (hotkey) {
            case "enter":
                var target = $(e.target);
                this._process_filter_search(target)
                break;
            }
        }
    },
    _process_filter_search: function(target, options) {
        const searchModel = this.env.searchModel;
        options = options || {};
        var value = target.val() || options.value;
        if (!!!value) {
            return
        }
        var field_string = target && target.attr('alt')
        var searchGroupId = target && parseInt(target.attr('searchGroupId'));
        var op_select = target.parent() && target.parent().find('select') && target.parent().find('select')[0];
        var selected_operator = op_select && op_select && op_select.options[op_select.selectedIndex];
        var operator = selected_operator && selected_operator.value || options.operator_value
        var operator_description = selected_operator && selected_operator.text || options.operator_str
        if (searchGroupId) {
            searchModel.deactivateGroup(searchGroupId);
        }
        var field_name = target.attr('data-field') == 'display_name' ? 'name' : target.attr('data-field');
        const domainArray = []
        domainArray.push([field_name, operator, value]);
        const descriptionArray = [field_string, operator_description, value || ''];
        const preFilters = [{
            description: descriptionArray.join(" "),
            domain: domainArray,
            type: 'filter',
        }];
        target.attr('searchGroupId', searchModel.nextGroupId);
        searchModel.createNewFilters(preFilters);
    },
    do_advance_search: function(column, domains) {
        const searchModel = this.env.searchModel;
        let descriptionArray;
        let field_string = column.string;
        if (domains.length > 1) {
            var betweens = []
            for (let domain of domains) {
                betweens.push(domain[2])
            }
            descriptionArray = [field_string, "is between", betweens.join(" of ") || ''];
        }
        if (domains.length == 1) {
            var domain = domains[0]
            const option = this.getSelectOptions(column).find(obj => obj.symbol === domain[1]);
            descriptionArray = [field_string, option.description, domain[2]];
        }
        if (column.searchGroupId) {
            searchModel.deactivateGroup(column.searchGroupId);
        }
        if (descriptionArray) {
            const preFilter = [{
                description: descriptionArray.join(" "),
                domain: domains,
                type: 'filter',
            }]
            column.searchGroupId = searchModel.nextGroupId;
            searchModel.createNewFilters(preFilter);
        } else {
            searchModel.search();
        }
    },
    _onChangedInputSearch: function(e, column) {
        let elements = document.querySelectorAll('.o_input.inline-search.adv_input')
        let element;
        let searchGroupId;
        let dateSearch = false;
        if (elements.length == 0) {
            elements = document.querySelectorAll('div.adv_input')
            element = $(elements[0])
            searchGroupId = column.searchGroupId;
            dateSearch = true;
        } else {
            element = $(elements[0])
            searchGroupId = element && parseInt(element.attr('searchGroupId'));
        }
        const target = $(e.target);
        const op_select = target.parent() && target.parent().find('select') && target.parent().find('select')[0];
        const selected_operator = op_select && op_select && op_select.options[op_select.selectedIndex];
        const selectedValue = selected_operator && selected_operator.value
        const selectedStr = selected_operator && selected_operator.text

        if ((selectedValue == '!=' && selectedStr == 'is set') || (selectedValue == '=' && selectedStr == 'is not set')) {
            element.css('display', 'none');
            $('.inline-search.adv_input').css('display', 'none');
            const searchModel = this.env.searchModel;
            if (searchGroupId) {
                searchModel.deactivateGroup(searchGroupId);
            }
            const domainArray = []
            var field_name = column.name == 'display_name' ? 'name' : column.name;
            var field_string = column.string;
            const descriptionArray = [field_string, selectedStr];
            if (selectedValue == '!=' && selectedStr == 'is set')
                domainArray.push([field_name, "!=", false]);
            else if (selectedValue == '=' && selectedStr == 'is not set')
                domainArray.push([field_name, "=", false]);
            const preFilter = [{
                description: descriptionArray.join(" "),
                domain: domainArray,
                type: 'filter',
            }];
            element.attr('searchGroupId', searchModel.nextGroupId);
            column.searchGroupId = searchModel.nextGroupId;
            searchModel.createNewFilters(preFilter);
        }
        else {
            if (dateSearch) {
                if (selectedValue == 'between') {
                    element.css('display', 'block');
                    $('.inline-search.adv_input').css('display', 'none');
                }else {
                    element.css('display', 'none');
                    $('.inline-search.adv_input').css('display', 'block');
                }
            } else
                element.css('display', 'block');
        }
    },
    _onChangedSelectionSearch: function(e, column) {
        if (!this.editable) {
            const searchModel = this.env.searchModel;
            var target = $(e.target);
            var searchGroupId = target && parseInt(target.attr('searchGroupId'));
            var op_select = target.parent() && target.parent().find('select') && target.parent().find('select')[0];
            var selected_operator = op_select && op_select && op_select.options[op_select.selectedIndex];
            var selectedValue = selected_operator && selected_operator.value
            var selectedStr = selected_operator && selected_operator.text
            if (searchGroupId) {
                searchModel.deactivateGroup(searchGroupId);
            }
            if (!selectedValue) {
                column.selected_value = "";
                searchModel.search();
                return
            }
            var field_name = target.attr('data-field');
            var field_string = target && target.attr('alt') || `"${field_name}"`
            const domainArray = []
            domainArray.push([field_name, "=", selectedValue]);
            const descriptionArray = [field_string, "is", selectedStr];
            const preFilter = [{
                description: descriptionArray.join(" "),
                domain: domainArray,
                type: 'filter',
            }];
            column.selected_value = selectedValue
            target.attr('searchGroupId', searchModel.nextGroupId);
            searchModel.createNewFilters(preFilter);
        }
    },
    getLeftFreezeColumn: function(column) {
        if (this.leftFreezeColumn)
            return column.name == this.leftFreezeColumn.name;
        else
            return false
    },
    getRightFreezeColumn: function(column) {
        if (this.rightFreezeColumn)
            return column.name == this.rightFreezeColumn.name;
        else
            return false
    },
    freezeColum: function(e, column, freezePosition) {
        e.preventDefault();
        e.stopPropagation();

        const table = this.tableRef.el;
        if (table == null) {
            return
        }
        const headers = [...table.querySelectorAll("thead th:not(.o_list_actions_header)")];
        const footers = [...table.querySelectorAll("tfoot td")];
        const rows = [...table.querySelectorAll("tr.o_data_row")]

        const target = $(e.target)
        let active = false;
        if (target.hasClass('btn-light'))
            active = true
        if (active) {
            if (freezePosition == 'left')
                this.leftFreezeColumn = JSON.parse(JSON.stringify(column));
            else if (freezePosition == 'right')
                this.rightFreezeColumn = JSON.parse(JSON.stringify(column));

            $('.d-flex.mb-2.freeze label').removeClass().addClass( "btn btn-light" );
            target.removeClass( "btn btn-light" ).addClass( "btn btn-info" );
            $('.d-flex.mb-2.freeze .btn.btn-light').addClass("disabled pe-none")
        }
        else {
            if (freezePosition == 'left')
                this.leftFreezeColumn = false;
            else
                this.rightFreezeColumn = false;

            $('.d-flex.mb-2.freeze label').removeClass().addClass( "btn btn-light" );
            target.removeClass( "btn btn-info" ).addClass( "btn btn-light" );
            $('.d-flex.mb-2.freeze label').removeClass("disabled pe-none")
            this._saveFreezeColumn(freezePosition)
        }
        // clear freeze
        this._clearFreezeColumns(headers, footers, rows);
        if (this.leftFreezeColumn) {
            this._freezeColumnFromLeft(headers, footers, rows)
        }
        if (this.rightFreezeColumn) {
            this._freezeColumnFromRight(headers, footers, rows)
        }
    },
    clearFreeze: function() {
        const table = this.tableRef.el;
        if (table == null) {
            return
        }
        const headers = [...table.querySelectorAll("thead th:not(.o_list_actions_header)")];
        const footers = [...table.querySelectorAll("tfoot td")];
        const rows = [...table.querySelectorAll("tr.o_data_row")]
        this._clearFreezeColumns(headers, footers, rows);
    },
    _clearFreezeColumns: function(headers, footers, rows) {
        headers.forEach((th, index) => {
            th.style.setProperty("position", "relative", "important"); th.style.left = 0; th.style.right = 0; th.style.zIndex = 1; th.style.setProperty("box-shadow", "unset"); th.style.setProperty('background-color', 'unset');
        });
        footers.forEach((tr, index) => {
            tr.style.setProperty("position", "relative", "important"); tr.style.left = 0; tr.style.right = 0; tr.style.zIndex = 1; tr.style.setProperty("box-shadow", "unset");
        });
        rows.forEach((tr, index) => {
            let checkbox = [...tr.querySelectorAll("td.o_list_record_selector")];
            let columns = checkbox.concat([...tr.querySelectorAll(".o_data_cell")]);
            columns.forEach((td, index) => {
                td.style.setProperty("position", "relative", "important"); td.style.left = 0; td.style.right = 0; td.style.setProperty("box-shadow", "unset");
                td.style.setProperty('z-index', 'unset');
            });
        });
    },
    _freezeColumnFromLeft: function(headers, footers, rows) {
        let letgo = false
        let leftSize = 0;
        let leftSizeParent = 0;
        let indexFreeze = -1;
        let parentIds = []
        headers.forEach((th, index) => {
            const field_name = th.getAttribute('data-name')
            const field = this.allColumns.find(field => field.name === field_name);
            if (this.leftFreezeColumn && !letgo) {
                if (field && field.name === this.leftFreezeColumn.name) {
                    th.style.setProperty('box-shadow', '#ccc -2px 0 2px -2px inset')
                    letgo = true;
                    indexFreeze = index;
                }
                if (!field && field_name)
                    parentIds.push({id: field_name.split('_')[2], offset: leftSize})
                th.style.setProperty('background-color', 'var(--ListRenderer-thead-bg-color)')
                th.style.setProperty("position", "sticky", "important");
                th.style.left = `${leftSize}px`;
                th.style.zIndex = 2;
                leftSize += th.offsetWidth
            }
            const parent_name = th.getAttribute('data-parent')
            if (parent_name) {
                const parent = parentIds.find((parent) => parent.id == parent_name)
                if (parent) {
                    if (leftSizeParent == 0)
                        leftSizeParent = parent.offset
                    th.style.setProperty("position", "sticky", "important");
                    th.style.left = `${leftSizeParent}px`;
                    th.style.zIndex = 2;
                    th.style.backgroundColor = 'var(--ListRenderer-thead-bg-color)'
                    leftSizeParent += th.offsetWidth
                }
            }
        });
        leftSize = 0;
        footers.forEach((tr, index) => {
            if (index <= indexFreeze) {
                tr.style.setProperty("position", "sticky", "important");
                tr.style.left = `${leftSize}px`;
                tr.style.zIndex = 1;
                tr.style.backgroundColor = 'var(--ListRenderer-thead-bg-color)';
                leftSize += tr.offsetWidth
            }
            if (index == indexFreeze) {
                tr.style.setProperty('box-shadow', '#ccc -2px 0 2px -2px inset')
            }
        });
        rows.forEach((tr, index) => {
            letgo = false;
            leftSize = 0;
            let checkbox = [...tr.querySelectorAll("td.o_list_record_selector")];
            let columns = checkbox.concat([...tr.querySelectorAll(".o_data_cell")]);
            columns.forEach((td, index) => {
                const field_name = td.getAttribute('name')
                const field = this.allColumns.find(field => field.name === field_name);
                if (!letgo) {
                    td.style.setProperty("position", "sticky", "important");
                    td.style.left = `${leftSize}px`;
                    td.style.backgroundColor = 'var(--ListRenderer-thead-bg-color)'
                    td.style.zIndex = 1;
                    leftSize += td.offsetWidth;
                    if (field && field.name === this.leftFreezeColumn.name) {
                        td.style.setProperty('box-shadow', '#ccc -2px 0 2px -2px inset')
                        letgo = true;
                    }
                }
            });
        });
        this._saveFreezeColumn('left');
    },
    _freezeColumnFromRight: function(headers, footers, rows) {
        let rightFreezeColumns = [];
        let rightFreezeColumnsWidths = [];
        let rightfound = false;
        let indexFreeze = -1;
        headers.forEach((th, index) => {
            const field_name = th.getAttribute('data-name')
            const field = this.allColumns.find(field => field.name === field_name);
            if (this.rightFreezeColumn && field && field.name === this.rightFreezeColumn.name) {
                th.style.setProperty('box-shadow', '#ccc 2px 0 2px -2px inset')
                rightfound = true
            }
            if (rightfound) {
                th.style.setProperty('background-color', 'var(--ListRenderer-thead-bg-color)')
                th.style.setProperty("position", "sticky", "important");
                th.style.zIndex = 2;
                rightFreezeColumns.push(th)
                rightFreezeColumnsWidths.push(th.offsetWidth)
                if (indexFreeze == -1)
                    indexFreeze = index;
            }
        });
        let freezeColumnW = []
        rightFreezeColumns.forEach((th) => {
            th.style.right = `${rightFreezeColumnsWidths.reduce((pv, cv) => pv + cv, 0) - th.offsetWidth}px`;
            freezeColumnW.push(rightFreezeColumnsWidths.shift())
        })
        footers.forEach((tr, index) => {
            if (index == indexFreeze) {
                tr.style.setProperty('box-shadow', '#ccc 2px 0 2px -2px inset')
            }
            if (index >= indexFreeze) {
                tr.style.setProperty("position", "sticky", "important");
                tr.style.zIndex = 1;
                tr.style.backgroundColor = 'var(--ListRenderer-thead-bg-color)';
                tr.style.right = `${freezeColumnW.reduce((pv, cv) => pv + cv, 0) - tr.offsetWidth}px`;
                freezeColumnW.shift()
            }
        });

        rows.forEach((tr, index) => {
            let checkbox = [...tr.querySelectorAll("td.o_list_record_selector")];
            let columns = checkbox.concat([...tr.querySelectorAll(".o_data_cell")]);
            rightFreezeColumns = []
            rightFreezeColumnsWidths = []
            rightfound = false;
            columns.forEach((td, index) => {
                const field_name = td.getAttribute('name')
                const field = this.allColumns.find(field => field.name === field_name);
                if (this.rightFreezeColumn && field && field.name === this.rightFreezeColumn.name) {
                    td.style.setProperty('box-shadow', '#ccc 2px 0 2px -2px inset')
                    rightfound = true
                }
                if (rightfound) {
                    td.style.setProperty("position", "sticky", "important");
                    td.style.backgroundColor = 'var(--ListRenderer-thead-bg-color)'
                    td.style.zIndex = 1;
                    rightFreezeColumns.push(td)
                    rightFreezeColumnsWidths.push(td.offsetWidth)
                }
            });
            rightFreezeColumns.forEach((td) => {
                td.style.right = `${rightFreezeColumnsWidths.reduce((pv, cv) => pv + cv, 0) - td.offsetWidth}px`;
                rightFreezeColumnsWidths.shift()
            })
        });
        this._saveFreezeColumn('right');
    },
    _loadFreezeColumn() {
        const columnFreeze = getConfig(getKey(this.props.list.resModel), 'odoo_table_column_freeze')
        if (columnFreeze){
            for (const prop in columnFreeze) {
                const field = this.allColumns.find(field => field.name == prop);
                if (columnFreeze[prop] == 'left' && !this.leftFreezeColumn)
                    this.leftFreezeColumn = field
                if (columnFreeze[prop] == 'right' && !this.rightFreezeColumn)
                    this.rightFreezeColumn = field
            }
        }
    },
    _saveFreezeColumn(direction) {
        let dataFreeze = getConfig(getKey(this.props.list.resModel), 'odoo_table_column_freeze')
        if (!dataFreeze)
            dataFreeze = {}

        let propDelete = false
        for (const prop in dataFreeze) {
            if (dataFreeze[prop] == direction) {
                propDelete = prop;
            }
        }
        delete dataFreeze[propDelete]
        if (this.leftFreezeColumn && direction == 'left')
            dataFreeze[this.leftFreezeColumn.name] = direction;
        if (this.rightFreezeColumn && direction == 'right')
            dataFreeze[this.rightFreezeColumn.name] = direction;

        setConfig(getKey(this.props.list.resModel), 'odoo_table_column_freeze', dataFreeze)
    },
    isSortAscending(column) {
        const { orderBy } = this.props.list;
        if (orderBy.length == 0)
            return false
        if (orderBy[0].name === column.name) {
            return orderBy[0].asc;
        }
        return false;
    },
    isSortDescending(column) {
        const { orderBy } = this.props.list;
        if (orderBy.length == 0)
            return false
        if (orderBy[0].name === column.name) {
            return !orderBy[0].asc;
        }
        return false;
    },
    _resetSort: async function(column, asc) {
        if ((this.isSortAscending(column) && asc) || (this.isSortDescending(column) && !asc)) {
            const list = this.props.list;
            const fieldName = column.name;
            list.removeSort(fieldName);
            $('.d-flex.mb-2.sort label').removeClass().addClass( "btn btn-light" );
            return true
        }
        return false
    },
    onColumnTitleMouseUp() {
        if (this.resizing) {
            this.preventReorder = true;
        }
    },
    onClickSortColumn(column) {
        if (this.preventReorder) {
            this.preventReorder = false;
            return;
        }
        if (this.props.list.editedRecord || this.props.list.model.useSampleModel) {
            return;
        }
        const fieldName = column.name;
        const list = this.props.list;
        if (this.isSortable(column)) {
            list.sortBy(fieldName);
            setTimeout(() => {
                this.freezeColumnWidths()
            }, 1000);
        }
    },
    onClickSortColumnDir: async function(e, column, asc) {
        e.preventDefault();
        e.stopPropagation();

        if (await this._resetSort(column, asc)) {
            setTimeout(() => {
                this.freezeColumnWidths()
            }, 1000);
            return
        }

        const fieldName = column.name;
        const list = this.props.list;
        if (this.preventReorder) {
            this.preventReorder = false;
            return;
        }
        if (this.props.list.editedRecord || this.props.list.model.useSampleModel) {
            return;
        }
        if (this.isSortable(column)) {
            await list.sortByDirection(fieldName, asc);
            // don't resize column when reordering.
            this.keepColumnWidths = true;
            setTimeout(() => {
                this.freezeColumnWidths()
            }, 1000);
        }
    },
    async resetTableFormatting() {
        const prop = getKey(this.props.list.resModel)

        let tableFreeze = getConfigData('odoo_table_column_freeze')
        delete tableFreeze[prop]
        setConfigData('odoo_table_column_freeze', tableFreeze)

        let tableWidth = getConfigData('odoo_table_column_width')
        delete tableWidth[prop]
        setConfigData('odoo_table_column_width', tableWidth)

        this.freezeColumnWidths()
        this.clearFreeze()
    },
    shouldReverseHeader(column) {
        return this.isNumericColumn(column);
    }
});

ListRenderer.InputField = "advance_filter_listview.InputField";
ListRenderer.DateField = "advance_filter_listview.DateField";
ListRenderer.DatetimeField = "advance_filter_listview.DatetimeField";
ListRenderer.SelectionField = "advance_filter_listview.SelectionField";
ListRenderer.components = {
    ...ListRenderer.components,
    DatePickerAdvanced: DatePickerAdvanced,
    DateTimePickerAdvanced: DateTimePickerAdvanced,
};
ListRenderer.defaultProps = {
    ...ListRenderer.defaultProps,
    canShowAdvanceSearch: false,
    leftFreezeColumn: false,
    rightFreezeColumn: false
};