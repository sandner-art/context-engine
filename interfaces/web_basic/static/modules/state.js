// interfaces/web_basic/static/modules/state.js
// Using simple exports for now, could encapsulate later if needed

export let socket = null;
export let currentLogLevel = 'user';
export let currentPlayerId = 'player_dave'; // Initial value from config
export let currentScenarioName = null;
export let currentLocationName = 'Unknown';
export let commandHistory = [];
export let historyIndex = -1;
export let isHistoryDropdownVisible = false;

// Setters to potentially encapsulate state changes later
export function setSocket(newSocket) { socket = newSocket; }
export function setLogLevel(level) { currentLogLevel = level; }
export function setPlayerId(id) { currentPlayerId = id; }
export function setScenarioName(name) { currentScenarioName = name; }
export function setLocationName(name) { currentLocationName = name; }
export function setCommandHistory(history) { commandHistory = history; }
export function setHistoryIndex(index) { historyIndex = index; }
export function setHistoryDropdownVisible(visible) { isHistoryDropdownVisible = visible; }