// interfaces/web_basic/static/script.js

// --- Global Variables ---
let socket = null;
let currentLogLevel = 'user';
let currentPlayerId = 'player'; // Assume default, TODO: Update dynamically if possible
let currentScenarioName = null; // Track name from scenario loading perspective
let currentLocationName = 'Unknown'; // Track current location name

// --- DOM Element References ---
// Ensure all relevant elements are captured
const simulationStatusSpan = document.getElementById('simulation-status');
const scenarioInfoSpan = document.getElementById('scenario-info');
const scenarioSelect = document.getElementById('scenario-select');
const loadScenarioButton = document.getElementById('load-scenario-button');
const currentLocationNameH3 = document.getElementById('current-location-name');
const interactionWindowDiv = document.getElementById('interaction-window');
const agentListUl = document.getElementById('agents-list');
const debugToggleCheckbox = document.getElementById('debug-log-toggle');
const logOutputDiv = document.getElementById('log-output');
const commandInput = document.getElementById('command-input');
const sendCommandButton = document.getElementById('send-command-button');

// --- API Base URL ---
const API_BASE = '/api/v1'; // Assuming API routes are prefixed

// --- DOM Ready ---
document.addEventListener('DOMContentLoaded', () => {
    console.log("DOM fully loaded and parsed");

    // --- Event Listeners ---
    if (commandInput) {
        commandInput.addEventListener('keypress', (e) => { if (e.key === 'Enter') sendCommand(); });
        console.log("Command input 'Enter' listener attached.");
    } else { console.error("#command-input not found!"); }

    if (sendCommandButton) {
        sendCommandButton.addEventListener('click', sendCommand); // Listener for button click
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
        currentLocationName = locationName || 'Unknown'; // Update global tracker
    } else { console.warn("#current-location-name element not found"); }

    if (interactionWindowDiv) {
        console.log(`Attempting to update interaction window. Type: ${type}`); // Debug log
        interactionWindowDiv.innerHTML = ''; // Clear previous
        const contentElement = document.createElement('div');
        contentElement.className = `interaction-${type}`;
        // Replace newlines for display, handle potential null description
        contentElement.innerHTML = (description || "Nothing further to see.").replace(/\n/g, '<br>');
        interactionWindowDiv.appendChild(contentElement);
        console.log(`Interaction window updated successfully with content for ${locationName}.`); // Debug log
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
        const response = await fetch(`${API_BASE}${endpoint}`, config); // Prepend API_BASE
        if (!response.ok) {
            let errorDetail = `HTTP error! Status: ${response.status}`;
            let errorBody = null; // Store parsed body if possible
            try {
                errorBody = await response.json(); // Try to parse JSON first
                errorDetail = errorBody.detail || errorDetail; // Use FastAPI's detail field
            } catch (e) {
                 try {
                     // If not JSON, try to get text
                     const textBody = await response.text();
                     if (textBody) errorDetail += ` - ${textBody}`;
                 } catch (textErr) { /* Ignore if text also fails */ }
            }
            // Construct a more informative Error object
            const error = new Error(errorDetail);
            error.status = response.status; // Attach status code
            error.body = errorBody; // Attach parsed body if available
            throw error;
        }
        if (response.status === 204) { return null; }
        const data = await response.json();
        console.log(`API Response for ${endpoint}:`, data); // Log success response
        return data;
    } catch (error) {
        console.error(`API Fetch Error for ${endpoint}:`, error); // Log the full error object
        // --- IMPROVED LOGGING ---
        let displayError = error.message || 'Unknown API fetch error';
        // Add status if available and not already in message
        if (error.status && !displayError.includes(`Status: ${error.status}`)) {
             displayError = `Status ${error.status}: ${displayError}`;
        }
        addLogMessage(`API Error (${endpoint}): ${displayError}`, 'error');
        // --- END IMPROVEMENT ---
        throw error; // Re-throw the original error object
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
        currentScenarioName = data?.scenario_name; // Update global tracker
        if (scenarioInfoSpan && data) {
            scenarioInfoSpan.textContent = `Scenario: ${data.scenario_name || 'None loaded'}`;
        }
        // Update dropdown selection AFTER fetching current scenario
        if (currentScenarioName && scenarioSelect?.options.length > 1) { // Check if dropdown is populated
            let found = false;
            for (let i = 0; i < scenarioSelect.options.length; i++) {
                if (scenarioSelect.options[i].value === currentScenarioName) {
                    scenarioSelect.selectedIndex = i;
                    found = true;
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
        agentListUl.innerHTML = ''; // Clear list
        if (agents && Array.isArray(agents) && agents.length > 0) {
            agents.forEach(agent => { const li=document.createElement('li'); li.textContent = `${agent.name||agent.node_id} (${agent.node_id})`; li.dataset.agentId = agent.node_id; /* TODO: Add click handler */ agentListUl.appendChild(li); });
        } else { agentListUl.innerHTML = '<li>No agents registered.</li>'; }
    } catch (error) { if (agentListUl) agentListUl.innerHTML = '<li>Error loading agents.</li>'; }
}

// Specific function to get and display the location view
async function fetchAndDisplayLocation() {
     addLogMessage("Looking around...", "info"); // Log user intent
     try {
        // Use sendCommandInternal to leverage its response handling
        await sendCommandInternal('look');
    } catch (error) {
        // Error is already logged by sendCommandInternal/fetchAPI
        updateInteractionDisplay('Error', `Failed to execute look command.`, 'error');
    }
}

async function populateScenarioDropdown() {
    if (!scenarioSelect || !loadScenarioButton) {
        console.error("Scenario select or button element not found for population.");
        return;
    }
    console.log("Attempting to populate scenario dropdown..."); // Debug log
    scenarioSelect.disabled = true; loadScenarioButton.disabled = true;
    scenarioSelect.innerHTML = '<option value="">Loading...</option>'; // Clear and show loading
    try {
        const scenarios = await fetchAPI('/scenarios/available');
        // Ensure scenarios is an array before proceeding
        if (scenarios && Array.isArray(scenarios)) {
            // Re-get element references just in case they were lost? (Unlikely but safe)
            const selectElement = document.getElementById('scenario-select');
            const buttonElement = document.getElementById('load-scenario-button');
            if (!selectElement || !buttonElement) throw new Error("UI elements missing post-fetch");

            selectElement.innerHTML = ''; // Clear loading/previous options
            if (scenarios.length > 0) {
                 const defaultOption = document.createElement('option'); defaultOption.value = ""; defaultOption.textContent = "-- Select --"; selectElement.appendChild(defaultOption);
                 scenarios.forEach(name => { const option = document.createElement('option'); option.value = name; option.textContent = name; selectElement.appendChild(option); });
                 selectElement.disabled = false; buttonElement.disabled = false;
                 console.log("Successfully populated scenario dropdown:", scenarios);
                 // After populating, try to select the currently loaded one
                 await updateCurrentScenarioInfo(); // Ensure current info/selection is updated
            } else {
                const option = document.createElement('option'); option.value = ""; option.textContent = "None found"; selectElement.appendChild(option); console.warn("No available scenarios returned from API.");
                // Keep controls disabled
            }
        } else {
            // Handle cases where API returns something other than an array (or null/undefined)
            throw new Error(`Invalid response format for available scenarios: ${JSON.stringify(scenarios)}`);
        }
    } catch (error) {
        console.error('Populate Scenario Dropdown failed:', error); // Specific console error
        if(scenarioSelect) scenarioSelect.innerHTML = '<option value="">Error</option>';
        // Keep controls disabled on error
        if(scenarioSelect) scenarioSelect.disabled = true;
        if(loadScenarioButton) loadScenarioButton.disabled = true;
    }
}


async function loadScenario(scenarioName) {
    addLogMessage(`Attempting to load scenario: ${scenarioName}...`, 'api-call');
    if(loadScenarioButton) loadScenarioButton.disabled = true; // Disable button
    if(scenarioSelect) scenarioSelect.disabled = true; // Disable select
    try {
        const response = await fetchAPI(`/scenarios/load/${scenarioName}`, { method: 'POST' });
        if (response.success) {
            addLogMessage(`API Ack: Load initiated for '${response.scenario_name}'. ${response.message || ''}`, 'api-success');
            // UI updates occur via WebSocket SCENARIO_LOADED event
        } else {
             addLogMessage(`API Error: Failed to initiate load for '${scenarioName}': ${response.error || 'Unknown reason'}`, 'api-error');
             // Re-enable controls on initiation failure
             if(loadScenarioButton) loadScenarioButton.disabled = false;
             if(scenarioSelect) scenarioSelect.disabled = false;
        }
    } catch (error) { /* Error logged by fetchAPI */
        // Re-enable controls on fetch failure
        if(loadScenarioButton) loadScenarioButton.disabled = false;
        if(scenarioSelect) scenarioSelect.disabled = false;
     }
    // Note: Controls are re-enabled by populateScenarioDropdown or WS event if successful load occurs later
}

// Refactored to handle parsing and UI update specifically for look/examine
async function sendCommandInternal(commandText) {
    if (!commandText) return; // Exit if command is empty
    const lowerCommand = commandText.trim().toLowerCase(); // Use trimmed lower case for checks
    console.log(`Sending internal command: '${commandText}'`); // Log the command being sent

    // --- Define the request body explicitly ---
    const requestBody = { text: commandText };
    // --- Log the exact body being sent before the API call ---
    console.log("Request Body for /command:", JSON.stringify(requestBody));

    try {
       // Call fetchAPI, passing the explicit request body
       const response = await fetchAPI('/command', {
           method: 'POST',
           body: requestBody // Pass the defined body object
       });

       // Determine log type based on response status (handle potential missing status)
       const logType = response.status && response.status.startsWith('error') ? 'api-error' : 'api-success';
       // Determine display message (handle potential missing message/status)
       const displayMessage = response.message || response.status || 'Command processed (no message).';

       // Log the outcome of the API call
       addLogMessage(`API Response: ${displayMessage}`, logType);

       // --- Handle specific command responses for Interaction Window ---
       // Check if it was a 'look' command AND the API reported success
       if (lowerCommand === 'look' && response.status === 'processed_look_success' && response.message) {
            console.log("Look command successful, parsing message for UI update...");
            // Attempt to parse Name and Description (assuming format "[Name]\nDescription")
            const parts = response.message.split('\n');
            const nameMatch = parts[0].match(/^\[(.*?)\]/); // Extract name from brackets
            const name = nameMatch ? nameMatch[1] : currentLocationName; // Fallback to last known name
            const description = parts.slice(1).join('\n').trim(); // Join remaining lines

            updateInteractionDisplay(name, description, 'location'); // Update main view
       }
       // Check if it was an 'examine' command AND the API reported success (action sent)
       else if (lowerCommand.startsWith('examine') && response.status === 'processed_action_sent') {
            // If the command *succeeded* at the API level (meaning target was likely valid),
            // we wait for the ENTITY_EXAMINED WebSocket event to update the window
            // for consistency with game state. We logged the API success above.
            console.log("Examine command sent successfully, waiting for WS event for interaction window update.");
       }
       // Other successful commands (MOVE, GET, DROP, USE, SAY, INV) primarily give feedback via the log
       // and rely on WebSocket events for subsequent state changes (like location updates, inventory changes).

   } catch (error) {
       // Error is already logged by fetchAPI, but add a specific failure message here
       addLogMessage(`Failed to execute command '${commandText}'. Check console/API logs.`, 'api-error');
       // Optionally update interaction window on command failure?
       // updateInteractionDisplay("Error", `Command failed: ${error.message || 'Unknown reason'}`, 'error');
   }
}


async function sendCommand() {
    if (!commandInput || !sendCommandButton) return; // Ensure elements exist
    const commandText = commandInput.value.trim();
    if (!commandText) return;

    addLogMessage(`> ${commandText}`, 'command');
    commandInput.value = ''; // Clear input
    commandInput.disabled = true; // Disable during processing
    sendCommandButton.disabled = true;

    await sendCommandInternal(commandText); // Use internal handler

    commandInput.disabled = false; // Re-enable
    sendCommandButton.disabled = false;
    commandInput.focus(); // Set focus back to input
}


// --- WebSocket Handling ---
function connectWebSocket() {
    if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) { console.log("WebSocket already open."); return; }
    const wsUrl = `ws://${window.location.host}/ws/events`;
    addLogMessage(`Attempting to connect WebSocket to ${wsUrl}...`, 'info');
    try {
        socket = new WebSocket(wsUrl);
        socket.onopen = (event) => { console.log("WebSocket opened:", event); addLogMessage("WebSocket connection established.", "success"); };
        socket.onmessage = (event) => { try { const messageData = JSON.parse(event.data); handleWebSocketMessage(messageData); } catch (e) { console.error("WS parse error:", e); addLogMessage(`Non-JSON WS msg: ${event.data}`, 'warn'); } };
        socket.onerror = (event) => { console.error("WebSocket error:", event); addLogMessage("WebSocket connection error.", "error"); socket = null; };
        socket.onclose = (event) => { console.log("WebSocket closed:", event); addLogMessage(`WebSocket closed (Code: ${event.code}, Reason: ${event.reason||'N/A'}).`, event.wasClean?'warn':'error'); socket = null; /* setTimeout(connectWebSocket, 5000); */ };
    } catch (error) { console.error("WS creation error:", error); addLogMessage(`Failed to initiate WS connection: ${error}`, "error"); socket = null; }
}

function handleWebSocketMessage(message) {
    const { event_type, payload } = message;

    // --- Debug Log Handling ---
    if (currentLogLevel === 'debug') { try { addLogMessage(`DEBUG EVENT: ${event_type} | Payload: ${JSON.stringify(payload, null, 2)}`, 'debug-event'); } catch (e) { addLogMessage(`DEBUG EVENT: ${event_type} | Payload: (Error stringifying: ${e}) ${payload}`, 'debug-event'); } return; }

    // --- User-Friendly Log Handling & UI Updates ---
    console.log(`Handling WS Event (User Level): ${event_type}`, payload);
    let logMsg = null; let logType = 'event';

    switch (event_type) {
        case 'TURN_START':
            logMsg = `--- Turn ${payload.turn} Start ---`; logType = 'turn-marker';
            updateSimulationStatus(); break;
        case 'AGENT_SAID':
            logMsg = `${payload.agent_id}: "${payload.message}"`; logType = 'speech'; break;
        case 'AGENT_ACTION_EXECUTED':
            if (!payload.success) { logMsg = `Action Failed (${payload.agent_id} ${payload.action_type}): ${payload.error || 'Unknown error'}`; if (payload.details && payload.details.error) logMsg += ` (${payload.details.error})`; logType = 'action-error'; }
            else { /* Log specific successes */
                 if (payload.action_type === 'PICKUP') { logMsg = `${payload.agent_id} picked up ${payload.details?.target_id || 'an item'}.`; logType = 'action-success'; updateActiveAgents(); }
                 else if (payload.action_type === 'DROP') { logMsg = `${payload.agent_id} dropped ${payload.details?.target_id || 'an item'}.`; logType = 'action-success'; updateActiveAgents(); fetchAndDisplayLocation(); /* Item appears */ }
                 else if (payload.action_type === 'USE') { logMsg = `${payload.agent_id} used ${payload.parameters?.target_id || 'item'} on ${payload.parameters?.on_target_id || 'target'}. Outcome: ${payload.details?.outcome || '???'}`; logType = 'action-success'; }
            } break;
        case 'CHEST_UNLOCKED':
             logMsg = `${payload.agent_id} unlocked ${payload.target_id} with ${payload.item_id}!`; logType = 'world-event'; fetchAndDisplayLocation(); break;
        case 'ENTITY_EXAMINED':
             logMsg = `${payload.agent_id} examined ${payload.target_id}. Desc: "${payload.description}"`; logType = 'action-success';
             if (payload.agent_id === currentPlayerId) {
                 console.log("Player examined entity, updating interaction window via WS event.");
                 // Use description from payload, assume target_id is the "name" for display
                 updateInteractionDisplay(payload.target_id, payload.description, 'examine');
             } break;
        case 'AGENT_ENTERED_LOCATION':
             logMsg = `${payload.agent_id} entered ${payload.location_id}.`;
             if (payload.agent_id === currentPlayerId) {
                 addLogMessage("You entered a new area.", "info");
                 console.log("Player entered new location, triggering auto-look via WS event.");
                 setTimeout(fetchAndDisplayLocation, 50); // Fetch new view shortly after
             } break;
        case 'SCENARIO_LOADED':
            const scenarioName = payload.scenario_name || 'Unknown'; const success = payload.success; const errorMsg = payload.error;
            logMsg = `Scenario Load Event: ${scenarioName} - ${success ? 'Success' : 'Failed'}${errorMsg ? ` (${errorMsg})` : ''}`; logType = success ? 'system-success' : 'system-error';
            updateCurrentScenarioInfo(); // Update status bar and dropdown selection
            // Re-enable controls on successful load event
            if (success && loadScenarioButton && scenarioSelect) { loadScenarioButton.disabled = false; scenarioSelect.disabled = false; }
            break;
        case 'AGENTS_REGISTERED':
            logMsg = `Registered ${payload.count} agents of type '${payload.type}'.`; logType = 'system-info'; updateActiveAgents(); break;
        default:
            logMsg = `EVENT: ${event_type}`; break;
    }
    if (logMsg) { addLogMessage(logMsg, logType); }
}


// --- Initialization ---
async function initializeUI() {
    addLogMessage('Initializing UI...', 'info');
    if(interactionWindowDiv) interactionWindowDiv.textContent = 'Fetching initial state...';
    if(agentListUl) agentListUl.innerHTML = '<li>Fetching agents...</li>';

    connectWebSocket(); // Establish WebSocket connection

    // Populate dropdown FIRST, then fetch other state.
    await populateScenarioDropdown();

    // Fetch other initial states.
    const results = await Promise.allSettled([
        updateSimulationStatus(),
        updateCurrentScenarioInfo(), // Tries to set dropdown selection
        updateActiveAgents(),
        //fetchAndDisplayLocation() // <<<--- COMMENT OUT direct initial look here
    ]);
    console.log("Initial UI fetch results (excluding initial look):", results);

    // <<<--- ADD DELAYED LOOK --- >>>
    const initialLookDelay = 3000; // Increase delay to 3 seconds (adjust as needed)
    addLogMessage(`Waiting ${initialLookDelay / 1000}s before initial look...`, 'info');
    setTimeout(fetchAndDisplayLocation, initialLookDelay);
    // <<<--- END DELAYED LOOK --- >>>


    addLogMessage('UI Initialized.', 'info');
    if(commandInput) commandInput.focus();
}

// --- Run Initialization on Page Load ---
initializeUI();