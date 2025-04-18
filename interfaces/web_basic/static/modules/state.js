// interfaces/web_basic/static/modules/state.js

export let socket = null;
export let currentLogLevel = 'user';
export let currentPlayerId = 'player_dave'; // Default for minimal_test, adjust if needed
export let currentScenarioName = null;
export let currentLocationName = 'Unknown'; // For display
export let currentLocationId = null; // <<< NEW: Store the actual ID
export let commandHistory = [];
export let historyIndex = -1;
export let isHistoryDropdownVisible = false;

// Setters
export function setSocket(newSocket) { socket = newSocket; }
export function setLogLevel(level) { currentLogLevel = level; }
export function setPlayerId(id) { currentPlayerId = id; }
export function setScenarioName(name) { currentScenarioName = name; }
export function setLocationName(name) { currentLocationName = name; }
export function setLocationId(id) { currentLocationId = id; } // <<< NEW Setter
export function setCommandHistory(history) { commandHistory = history; }
export function setHistoryIndex(index) { historyIndex = index; }
export function setHistoryDropdownVisible(visible) { isHistoryDropdownVisible = visible; }