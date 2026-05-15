/** @odoo-module **/

import { browser } from "@web/core/browser/browser";
import { archParseBoolean } from "@web/views/utils";

export function getConfigData(config_id) {
    let sData = browser.localStorage.getItem(config_id);
    return sData ? JSON.parse(sData) : {}
}
export function setConfigData(config_id, value) {
    browser.localStorage.setItem(config_id, JSON.stringify(value));
}
export function setConfig(configKey, config_id, value) {
    let data = getConfigData(config_id)
    data[configKey] = value;
    browser.localStorage.setItem(config_id, JSON.stringify(data))
}
export function getConfig(configKey, config_id) {
    let data = getConfigData(config_id)
    const value = data[configKey] == null ? false : data[configKey]
    return value
}
export function getBoolValueFromXMLArch(archInfo, key, defaultValue) {
    const node = archInfo.xmlDoc.attributes.getNamedItem(key)
    return archParseBoolean(node, defaultValue)
}
export function getIntValueFromXMLArch(archInfo, key, defaultValue) {
    const node = archInfo.xmlDoc.attributes.getNamedItem(key)
    return node ? parseInt(node.value) : defaultValue
}
export function getKey(model) {
    const searchParams = new URLSearchParams(window.location.hash.replace('#', ''));
    const action = searchParams.get('action');
    const prop = `${model}.${action}`;
    return prop;
}