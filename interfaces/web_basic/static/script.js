// interfaces/web_basic/static/script.js

// --- Global Variables ---
let socket = null;
let currentLogLevel = 'user';
let currentPlayerId = 'player_dave'; // Default for minimal_test, adjust if needed
let currentScenarioName = null; // Track name from scenario loading perspective
let currentLocationName = 'Unknown'; // Track current location name
let commandHistory = [];
let historyIndex = -1; // Index for UP/DOWN arrow history OR dropdown selection
const MAX_HISTORY = 50; // Max commands to remember
let isHistoryDropdownVisible = false; // Track dropdown state

// --- DOM Element References ---
const simulationStatusSpan = document.getElementById('simulation-status');
const scenarioInfoSpan = document.getElementById('scenario-info');
const scenarioSelect = document.getElementById('scenario-select');
const loadScenarioButton = document.getElementById('load-scenario-button');
const currentLocationNameH3 = document.getElementById('current-location-name');
const interactionWindowDiv = document.getElementById('interaction-window');
const agentListUl = document.getElementById('agents-list');
const debugToggleCheckbox = document.getElementById('debug-log-toggle');
const logOutputDiv = document.getElementById('log-output');
const commandInputContainer = document.querySelector('.command-input-container'); // Container div
const commandInput = document.getElementById('command-input');
const sendCommandButton = document.getElementById('send-command-button');
const historyDropdown = document.getElementById('command-history-dropdown'); // Dropdown element

// --- API Base URL ---
const API_BASE = '/api/v1'; // Assuming API routes are prefixed

// --- DOM Ready ---
document.addEventListener('DOMContentLoaded', () => {
    console.log("DOM fully loaded and parsed");

    // --- Event Listeners ---
    if (commandInput) {
        commandInput.addEventListener('keydown', handleCommandInputKeydown); // Use keydown for history/dropdown nav
        commandInput.addEventListener('focus', showHistoryDropdown); // Show on focus
        // Hide dropdown when clicking outside the input container
        document.addEventListener('click', handleOutsideClick);
        console.log("Command input listeners (keydown, focus, outside click) attached.");
    } else { console.error("#command-input not found!"); }

    if (sendCommandButton) {
        sendCommandButton.addEventListener('click', sendCommand);
        console.log("Send command button listener attached.");
    } else { console.error("#send-command-button not found!"); }

    if (loadScenarioButton && scenarioSelect) {
        loadScenarioButton.addEventListener('click', () => {
            const scenarioName = scenarioSelect.value;
            if (scenarioName) { loadScenario(scenarioName); }
            else { addLogMessage("Please select a scenario.", "error"); }
        });
        console.log("Scenario load listener attached.");
    } else { console.warn("#scenario-select or #load-scenario-button not found."); }

    if (debugToggleCheckbox) {
        debugToggleCheckbox.addEventListener('change', function() {
            currentLogLevel = this.checked ? 'debug' : 'user';
            addLogMessage(`Log level set to: ${currentLogLevel}`, 'system-info');
            console.log(`Log level changed to: ${currentLogLevel}`);
        });
        console.log("Debug log toggle listener attached.");
    } else { console.warn("#debug-log-toggle not found."); }

    // --- Initial UI Setup ---
    initializeUI();
});

// --- Logging ---
function addLogMessage(message, type = 'info') {
    if (!logOutputDiv) { console.error("Log output element not found!"); return; }
    const logEntry = document.createElement('div');
    logEntry.classList.add('log-entry', `log-${type}`);
    const timestamp = new Date().toLocaleTimeString();
    const timestampSpan = document.createElement('span');
    timestampSpan.className = 'log-timestamp';
    timestampSpan.textContent = `[${timestamp}] `;
    logEntry.appendChild(timestampSpan);
    const messageSpan = document.createElement('span');
    messageSpan.textContent = message;
    logEntry.appendChild(messageSpan);
    logOutputDiv.appendChild(logEntry);
    logOutputDiv.scrollTop = logOutputDiv.scrollHeight; // Always scroll down
}

// --- Interaction Window Update ---
function updateInteractionDisplay(locationName, description, type = 'location') {
    if (currentLocationNameH3) {
        currentLocationNameH3.textContent = `Current Location: ${locationName || 'Unknown'}`;
        currentLocationName = locationName || 'Unknown';
    } else { console.warn("#current-location-name element not found"); }

    if (interactionWindowDiv) {
        console.log(`Attempting to update interaction window. Type: ${type}`);
        interactionWindowDiv.innerHTML = '';
        const contentElement = document.createElement('div');
        contentElement.className = `interaction-${type}`;
        contentElement.innerHTML = (description || "Nothing further to see.").replace(/\n/g, '<br>');
        interactionWindowDiv.appendChild(contentElement);
        console.log(`Interaction window updated successfully with content for ${locationName}.`);
    } else { console.error("#interaction-window element not found!"); }
}

// --- API Call Helper ---
async function fetchAPI(endpoint, options = {}) {
    const config = {
        method: 'GET',
        headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
        ...options,
        headers: { ...options.headers },
    };
    if (options.body && ['POST', 'PUT', 'PATCH'].includes(config.method)) {
        config.body = JSON.stringify(options.body);
    } else { delete config.body; }

    console.log(`Fetching API: ${endpoint} (${config.method})`);
    try {
        const response = await fetch(`${API_BASE}${endpoint}`, config);
        if (!response.ok) {
            let errorDetail = `HTTP error! Status: ${response.status}`;
            let errorBody = null;
            try { errorBody = await response.json(); errorDetail = errorBody.detail || errorDetail; }
            catch (e) { try { const textBody = await response.text(); if (textBody) errorDetail += ` - ${textBody}`; } catch (textErr) {} }
            const error = new Error(errorDetail); error.status = response.status; error.body = errorBody; throw error;
        }
        if (response.status === 204) { return null; }
        const data = await response.json();
        console.log(`API Response for ${endpoint}:`, data);
        return data;
    } catch (error) {
        console.error(`API Fetch Error for ${endpoint}:`, error);
        let displayError = error.message || 'Unknown API fetch error';
        if (error.status && !displayError.includes(`Status: ${error.status}`)) { displayError = `Status ${error.status}: ${displayError}`; }
        addLogMessage(`API Error (${endpoint}): ${displayError}`, 'error');
        throw error;
    }
}

// --- UI Update Functions ---
async function updateSimulationStatus() {
    try {
        const data = await fetchAPI('/simulation/status');
        if (simulationStatusSpan && data) {
            simulationStatusSpan.textContent = `Status: ${data.is_running ? 'Running' : 'Stopped'} | Turn: ${data.current_turn ?? 'N/A'}`;
        }
    } catch (error) { if (simulationStatusSpan) simulationStatusSpan.textContent = "Status: Error"; }
}

async function updateCurrentScenarioInfo() {
     try {
        const data = await fetchAPI('/scenarios/current');
        const previousScenario = currentScenarioName;
        currentScenarioName = data?.scenario_name;
        if (scenarioInfoSpan && data) {
            scenarioInfoSpan.textContent = `Scenario: ${data.scenario_name || 'None loaded'}`;
        }
        // Update dropdown selection if the scenario name changed or dropdown isn't set properly
        if ((currentScenarioName !== previousScenario || (scenarioSelect && scenarioSelect.value !== currentScenarioName)) && currentScenarioName && scenarioSelect?.options.length > 1) {
            let found = false;
            for (let i = 0; i < scenarioSelect.options.length; i++) {
                if (scenarioSelect.options[i].value === currentScenarioName) {
                    scenarioSelect.selectedIndex = i;
                    found = true;
                    console.log(`Set scenario dropdown to: ${currentScenarioName}`);
                    break;
                }
            }
            if (!found) console.warn(`Current scenario '${currentScenarioName}' not in dropdown.`);
        }
    } catch (error) { if (scenarioInfoSpan) scenarioInfoSpan.textContent = "Scenario: Error"; }
}

async function updateActiveAgents() {
    try {
        const agents = await fetchAPI('/agents');
        if (!agentListUl) return;
        agentListUl.innerHTML = '';
        if (agents && Array.isArray(agents) && agents.length > 0) {
            agents.forEach(agent => { const li=document.createElement('li'); li.textContent = `${agent.name||agent.node_id} (${agent.node_id})`; li.dataset.agentId = agent.node_id; /* TODO: Add click handler */ agentListUl.appendChild(li); });
        } else { agentListUl.innerHTML = '<li>No agents registered.</li>'; }
    } catch (error) { if (agentListUl) agentListUl.innerHTML = '<li>Error loading agents.</li>'; }
}

async function fetchAndDisplayLocationById(locationId = null) {
    let targetLocationId = locationId;
    if (!targetLocationId) { addLogMessage("Cannot fetch location: No location ID known.", "warn"); updateInteractionDisplay("Unknown", "Cannot determine current location.", "error"); return; }
    console.log(`Fetching details for location ID: ${targetLocationId}`);
    addLogMessage(`Updating view for ${targetLocationId}...`, "info");
     try {
        const nodeData = await fetchAPI(`/kg/nodes/${targetLocationId}`);
        if (nodeData && nodeData.data) {
             const name = nodeData.data.name || targetLocationId;
             const description = nodeData.data.description || "No description available.";
             updateInteractionDisplay(name, description, 'location');
        } else {
            const errorMsg = nodeData?.error || `Location node '${targetLocationId}' not found or no data.`;
            updateInteractionDisplay('Error', errorMsg, 'error');
            addLogMessage(`Location Fetch Error: ${errorMsg}`, 'api-error');
        }
    } catch (error) { updateInteractionDisplay('Error', `Failed to fetch location details for ${targetLocationId}.`, 'error'); }
}

async function populateScenarioDropdown() {
    if (!scenarioSelect || !loadScenarioButton) { console.error("Scenario select/button not found."); return; }
    console.log("Populating scenario dropdown...");
    scenarioSelect.disabled = true; loadScenarioButton.disabled = true;
    scenarioSelect.innerHTML = '<option value="">Loading...</option>';
    try {
        const scenarios = await fetchAPI('/scenarios/available');
        if (scenarios && Array.isArray(scenarios)) {
            const selectElement = document.getElementById('scenario-select'); // Re-get
            const buttonElement = document.getElementById('load-scenario-button');
            if (!selectElement || !buttonElement) throw new Error("UI elements missing post-fetch");
            selectElement.innerHTML = '';
            if (scenarios.length > 0) {
                 const defaultOption = document.createElement('option'); defaultOption.value = ""; defaultOption.textContent = "-- Select --"; selectElement.appendChild(defaultOption);
                 scenarios.forEach(name => { const option = document.createElement('option'); option.value = name; option.textContent = name; selectElement.appendChild(option); });
                 selectElement.disabled = false; buttonElement.disabled = false;
                 console.log("Populated dropdown:", scenarios);
                 await updateCurrentScenarioInfo(); // Set selection
            } else {
                const option = document.createElement('option'); option.value = ""; option.textContent = "None found"; selectElement.appendChild(option); console.warn("No scenarios returned.");
            }
        } else { throw new Error(`Invalid response for scenarios: ${JSON.stringify(scenarios)}`); }
    } catch (error) { console.error('Populate Dropdown failed:', error); if(scenarioSelect) scenarioSelect.innerHTML = '<option value="">Error</option>'; }
}

async function loadScenario(scenarioName) {
    addLogMessage(`Attempting to load scenario: ${scenarioName}...`, 'api-call');
    if(loadScenarioButton) loadScenarioButton.disabled = true;
    if(scenarioSelect) scenarioSelect.disabled = true;
    try {
        const response = await fetchAPI(`/scenarios/load/${scenarioName}`, { method: 'POST' });
        if (response.success) {
            addLogMessage(`API Ack: Load initiated for '${response.scenario_name}'. ${response.message || ''}`, 'api-success');
            // WS events handle subsequent UI updates
        } else {
             addLogMessage(`API Error: Failed load init for '${scenarioName}': ${response.error || 'Unknown'}`, 'api-error');
             if(loadScenarioButton) loadScenarioButton.disabled = false; // Re-enable on explicit failure
             if(scenarioSelect) scenarioSelect.disabled = false;
        }
    } catch (error) { /* Error logged by fetchAPI */
        if(loadScenarioButton) loadScenarioButton.disabled = false; // Re-enable on fetch error
        if(scenarioSelect) scenarioSelect.disabled = false;
     }
}

async function sendCommandInternal(commandText) {
     if (!commandText) return;
     const lowerCommand = commandText.trim().toLowerCase();
     console.log(`Sending internal command: ${commandText}`);
     const requestBody = { text: commandText };
     console.log("Request Body for /command:", JSON.stringify(requestBody));
     try {
        const response = await fetchAPI('/command', { method: 'POST', body: requestBody });
        const logType = response.status && response.status.startsWith('error') ? 'api-error' : 'api-success';
        const displayMessage = response.message || response.status || 'Command processed.';
        addLogMessage(`API Response: ${displayMessage}`, logType);

        // Handle explicit 'look' command response for immediate feedback
        if (lowerCommand === 'look' && response.status === 'processed_look_success' && response.message) {
             console.log("Manual Look successful, parsing message for UI update...");
             const parts = response.message.split('\n');
             const nameMatch = parts[0].match(/^\[(.*?)\]/);
             const name = nameMatch ? nameMatch[1] : currentLocationName;
             const description = parts.slice(1).join('\n').trim();
             updateInteractionDisplay(name, description, 'location');
        } else if (lowerCommand.startsWith('examine') && response.status === 'processed_action_sent') {
             console.log("Examine command sent, waiting for WS event.");
        }
    } catch (error) { addLogMessage(`Failed to execute command '${commandText}'.`, 'api-error'); }
}

// --- Command History Dropdown Functions ---

function populateHistoryDropdown() {
    if (!historyDropdown) return;
    historyDropdown.innerHTML = ''; // Clear previous items
    if (commandHistory.length === 0) {
        const noHistoryItem = document.createElement('div'); noHistoryItem.textContent = "(No history)";
        noHistoryItem.style.cssText = 'padding: 5px 10px; font-style: italic; color: #888;'; // Inline style
        historyDropdown.appendChild(noHistoryItem); return;
    }
    commandHistory.forEach((cmd, index) => {
        const item = document.createElement('div'); item.classList.add('history-item');
        item.textContent = cmd; item.dataset.index = index;
        item.addEventListener('mousedown', (e) => { e.preventDefault(); selectHistoryItem(cmd); });
        historyDropdown.appendChild(item);
    });
}

function showHistoryDropdown() {
    if (!historyDropdown || isHistoryDropdownVisible) return;
    console.log("Showing history dropdown");
    populateHistoryDropdown(); // Populate with latest history
    historyDropdown.classList.add('visible');
    isHistoryDropdownVisible = true;
    historyIndex = -1; // Reset arrow key index
    clearDropdownSelection(); // Clear visual selection
}

function hideHistoryDropdown() {
    if (!historyDropdown || !isHistoryDropdownVisible) return;
    console.log("Hiding history dropdown");
    historyDropdown.classList.remove('visible');
    isHistoryDropdownVisible = false;
}

function handleOutsideClick(event) { // Hide dropdown if click is outside container
    if (isHistoryDropdownVisible && commandInputContainer && !commandInputContainer.contains(event.target)) {
        hideHistoryDropdown();
    }
}

function selectHistoryItem(commandText) { // Called on item click or Enter
    if (commandInput) {
        commandInput.value = commandText;
        commandInput.focus();
        setTimeout(() => commandInput.selectionStart = commandInput.selectionEnd = commandInput.value.length, 0);
    }
    hideHistoryDropdown();
    historyIndex = -1;
}

function clearDropdownSelection() {
    if (!historyDropdown) return;
    historyDropdown.querySelectorAll('.history-item.selected').forEach(el => el.classList.remove('selected'));
}

function updateDropdownSelection(newIndex) { // Handles arrow key nav in dropdown
    if (!historyDropdown || !isHistoryDropdownVisible) return;
    const items = historyDropdown.querySelectorAll('.history-item');
    if (items.length === 0) return;
    clearDropdownSelection();
    // Clamp index: -1 means focus returns to input (conceptually)
    if (newIndex >= items.length) newIndex = items.length - 1;
    if (newIndex < -1) newIndex = -1;
    historyIndex = newIndex; // Update global index for dropdown nav state

    if (historyIndex >= 0) {
        const selectedItem = items[historyIndex];
        selectedItem.classList.add('selected');
        selectedItem.scrollIntoView({ block: 'nearest' });
        commandInput.value = selectedItem.textContent; // Preview in input
        setTimeout(() => commandInput.selectionStart = commandInput.selectionEnd = commandInput.value.length, 0);
    } else {
        // When index is -1, potentially restore original text? For now, leave it as the last previewed item.
        // commandInput.value = ''; // Option: clear input
    }
}

// --- Modified Keydown Handler for History Dropdown ---
function handleCommandInputKeydown(event) {
    const key = event.key;
    const inputElement = event.target;

    if (isHistoryDropdownVisible) { // Handle keys when dropdown is open
        if (key === 'Enter') {
            event.preventDefault();
            if (historyIndex >= 0) { selectHistoryItem(commandInput.value); } // Use current input val if selected
            else { hideHistoryDropdown(); } // Hide if nothing selected in dropdown
            sendCommand();
        } else if (key === 'ArrowUp') { event.preventDefault(); updateDropdownSelection(historyIndex - 1); }
        else if (key === 'ArrowDown') { event.preventDefault(); updateDropdownSelection(historyIndex + 1); }
        else if (key === 'Escape') { event.preventDefault(); hideHistoryDropdown(); }
        else { historyIndex = -1; clearDropdownSelection(); } // Typing resets selection
    } else { // Handle keys when dropdown is closed (standard arrow key history)
        if (key === 'Enter') { event.preventDefault(); sendCommand(); }
        else if (key === 'ArrowUp') {
            event.preventDefault();
            if (commandHistory.length > 0) {
                historyIndex++;
                if (historyIndex >= commandHistory.length) historyIndex = commandHistory.length - 1;
                inputElement.value = commandHistory[historyIndex];
                setTimeout(() => inputElement.selectionStart = inputElement.selectionEnd = inputElement.value.length, 0);
            }
        } else if (key === 'ArrowDown') {
            event.preventDefault();
            if (historyIndex >= 0) { // Only decrease if already navigating history
                historyIndex--;
                if (historyIndex < 0) { inputElement.value = ''; } // Clear when reaching start
                else { inputElement.value = commandHistory[historyIndex]; }
                setTimeout(() => inputElement.selectionStart = inputElement.selectionEnd = inputElement.value.length, 0);
            }
        } else { historyIndex = -1; } // Typing resets standard history index too
    }
}


// --- Modified sendCommand to handle history ---
async function sendCommand() {
    if (!commandInput || !sendCommandButton) return;
    const commandText = commandInput.value.trim();
    if (!commandText) return;

    addLogMessage(`> ${commandText}`, 'command');

    // Add to History
    if (commandHistory.length === 0 || commandHistory[0] !== commandText) {
        commandHistory.unshift(commandText);
        if (commandHistory.length > MAX_HISTORY) { commandHistory.pop(); }
    }
    historyIndex = -1; // Reset history index after sending

    commandInput.value = ''; // Clear input AFTER processing
    commandInput.disabled = true; sendCommandButton.disabled = true;
    hideHistoryDropdown(); // Ensure dropdown hidden

    await sendCommandInternal(commandText); // Use internal handler

    commandInput.disabled = false; sendCommandButton.disabled = false;
    commandInput.focus();
}


// --- WebSocket Handling ---
function connectWebSocket() {
    if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) { console.log("WS already open/connecting."); return; }
    const wsUrl = `ws://${window.location.host}/ws/events`;
    addLogMessage(`Connecting WebSocket: ${wsUrl}...`, 'info');
    try {
        socket = new WebSocket(wsUrl);
        socket.onopen = (event) => { console.log("WS opened:", event); addLogMessage("WebSocket connected.", "success"); };
        socket.onmessage = (event) => { try { const msg = JSON.parse(event.data); handleWebSocketMessage(msg); } catch (e) { console.error("WS parse err:", e); addLogMessage(`Non-JSON WS: ${event.data}`, 'warn'); } };
        socket.onerror = (event) => { console.error("WS error:", event); addLogMessage("WebSocket error.", "error"); socket = null; };
        socket.onclose = (event) => { console.log("WS closed:", event); addLogMessage(`WebSocket closed (Code: ${event.code}).`, event.wasClean?'warn':'error'); socket = null; };
    } catch (error) { console.error("WS create err:", error); addLogMessage(`WS init failed: ${error}`, "error"); socket = null; }
}

function handleWebSocketMessage(message) {
    const { event_type, payload } = message;
    if (currentLogLevel === 'debug') { /* ... debug logging ... */ try { addLogMessage(`DEBUG EVENT: ${event_type} | ${JSON.stringify(payload, null, 2)}`, 'debug-event'); } catch (e) { addLogMessage(`DEBUG EVENT: ${event_type} | (Stringify Error)`, 'debug-event'); } return; }

    console.log(`Handling WS Event: ${event_type}`, payload);
    let logMsg = null; let logType = 'event';

    switch (event_type) {
        case 'TURN_START':
            logMsg = `--- Turn ${payload.turn} Start ---`; logType = 'turn-marker'; updateSimulationStatus(); break;
        case 'AGENT_SAID':
            logMsg = `${payload.agent_id}: "${payload.message}"`; logType = 'speech'; break;
        case 'AGENT_ACTION_EXECUTED':
            if (!payload.success) { logMsg = `Action Failed (${payload.agent_id} ${payload.action_type}): ${payload.error||'?'}`; if(payload.details?.error) logMsg+=` (${payload.details.error})`; logType = 'action-error'; }
            else { /* Log specific successes */
                 if(payload.action_type === 'PICKUP') { logMsg = `${payload.agent_id} picked up ${payload.details?.target_id||'item'}.`; logType = 'action-success'; if(payload.agent_id === currentPlayerId) updateActiveAgents(); }
                 else if(payload.action_type === 'DROP') { logMsg = `${payload.agent_id} dropped ${payload.details?.target_id||'item'}.`; logType = 'action-success'; if(payload.agent_id === currentPlayerId) updateActiveAgents(); setTimeout(()=>fetchAndDisplayLocationById(currentLocationName), 50); /* Refresh location after drop */ } // Update location after drop
                 else if(payload.action_type === 'USE') { logMsg = `${payload.agent_id} used ${payload.parameters?.target_id||'item'} on ${payload.parameters?.on_target_id||'target'}. Outcome: ${payload.details?.outcome||'?'}`; logType = 'action-success'; }
            } break;
        case 'CHEST_UNLOCKED':
             logMsg = `${payload.agent_id} unlocked ${payload.target_id}!`; logType = 'world-event'; setTimeout(()=>fetchAndDisplayLocationById(currentLocationName), 50); break; // Look again
        case 'ENTITY_EXAMINED':
             logMsg = `${payload.agent_id} examined ${payload.target_id}.`; logType = 'action-success'; // Keep log simple
             if (payload.agent_id === currentPlayerId) {
                 console.log("Player examined, updating interaction window via WS.");
                 updateInteractionDisplay(payload.target_id, payload.description, 'examine'); // Update view
             } break;
        case 'AGENT_ENTERED_LOCATION':
             logMsg = `${payload.agent_id} entered ${payload.location_id}.`;
             if (payload.agent_id === currentPlayerId) {
                 addLogMessage("You entered a new area.", "info");
                 console.log("Player entered location, triggering location update via WS.");
                 setTimeout(() => fetchAndDisplayLocationById(payload.location_id), 50); // Update view
             } break;
        case 'SCENARIO_LOADED':
            const scenarioName = payload.scenario_name || 'Unknown'; const success = payload.success; const errorMsg = payload.error;
            logMsg = `Scenario Load: ${scenarioName} ${success ? 'OK' : 'FAILED'}${errorMsg?` (${errorMsg})`:''}`; logType = success ? 'system-success' : 'system-error';
            updateCurrentScenarioInfo(); // Updates status bar/dropdown
            if (success && loadScenarioButton && scenarioSelect) { loadScenarioButton.disabled = false; scenarioSelect.disabled = false; } // Re-enable controls
            break;
        case 'AGENTS_REGISTERED':
            logMsg = `Registered ${payload.count} agents (${payload.type}).`; logType = 'system-info'; updateActiveAgents(); break;
        default:
            logMsg = `EVENT: ${event_type}`; break;
    }
    if (logMsg) { addLogMessage(logMsg, logType); }
}


// --- Initialization ---
async function initializeUI() {
    addLogMessage('Initializing UI...', 'info');
    if(interactionWindowDiv) interactionWindowDiv.textContent = 'Initializing...';
    if(agentListUl) agentListUl.innerHTML = '<li>Initializing...</li>';

    connectWebSocket();

    // Populate dropdown FIRST, then fetch other state.
    await populateScenarioDropdown(); // This now calls updateCurrentScenarioInfo on success

    // Fetch other initial states.
    const results = await Promise.allSettled([
        updateSimulationStatus(),
        updateActiveAgents(),
        // Initial location fetch is now triggered by AGENT_ENTERED_LOCATION event
        // If that event doesn't fire quickly, user may need to type 'look' initially.
    ]);
    console.log("Initial UI fetch results:", results);

    addLogMessage('UI Initialized. Waiting for initial state events...', 'info');
    if(commandInput) commandInput.focus();
}

// --- Run Initialization ---
initializeUI();