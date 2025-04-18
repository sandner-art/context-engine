// interfaces/web_basic/static/modules/dom.js
// Exporting direct references to DOM elements

export const simulationStatusSpan = document.getElementById('simulation-status');
export const scenarioInfoSpan = document.getElementById('scenario-info');
export const scenarioSelect = document.getElementById('scenario-select');
export const loadScenarioButton = document.getElementById('load-scenario-button');
export const currentLocationNameH3 = document.getElementById('current-location-name');
export const interactionWindowDiv = document.getElementById('interaction-window');
export const agentListUl = document.getElementById('agents-list');
export const debugToggleCheckbox = document.getElementById('debug-log-toggle');
export const logOutputDiv = document.getElementById('log-output');
export const commandInputContainer = document.querySelector('.command-input-container');
export const commandInput = document.getElementById('command-input');
export const sendCommandButton = document.getElementById('send-command-button');
export const historyDropdown = document.getElementById('command-history-dropdown');

// Simple helper
export function getElement(selector) {
    return document.querySelector(selector);
}