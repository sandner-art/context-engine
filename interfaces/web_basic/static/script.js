// interfaces/web_basic/static/script.js

// --- DOM Element References ---
const turnNumberSpan = document.getElementById('turn-number');
const scenarioNameSpan = document.getElementById('scenario-name');
const scenarioDescSpan = document.getElementById('scenario-desc');
const scenarioSelect = document.getElementById('scenario-select');
const loadScenarioBtn = document.getElementById('load-scenario-btn');
const loadStatusDiv = document.getElementById('load-status');
const locationDescriptionPre = document.getElementById('location-description');
const commandInput = document.getElementById('command-input');
const sendCommandBtn = document.getElementById('send-command-btn');
const outputContentPre = document.getElementById('output-content');
const agentListUl = document.getElementById('agent-list');

// --- API Base URL ---
const API_BASE = '/api/v1';

// --- WebSocket ---
let socket = null; // Variable to hold the WebSocket connection
let currentScenarioName = null; // Store current scenario to avoid unnecessary refreshes

// --- Helper Functions ---

// Function to add messages to the output log
function logOutput(message, type = 'info') {
    const timestamp = new Date().toLocaleTimeString();
    const logEntry = document.createElement('div');
    logEntry.textContent = `[${timestamp}] ${message}`;
    if (type === 'error') { logEntry.style.color = '#ce9178'; logEntry.style.fontWeight = 'bold'; }
    else if (type === 'command') { logEntry.style.color = '#9cdcfe'; logEntry.style.fontStyle = 'italic'; }
    else if (type === 'event') { logEntry.style.color = '#4ec9b0'; } // Teal for events
    else if (type === 'dialogue') { logEntry.style.color = '#dcdcaa'; } // Yellow for dialogue
    // Insert at the top
    outputContentPre.insertBefore(logEntry, outputContentPre.firstChild);
    // Limit log length (optional)
    while (outputContentPre.childElementCount > 100) {
         outputContentPre.removeChild(outputContentPre.lastChild);
     }
}

// Function to update simulation status display
function updateStatusDisplay(statusData) {
    if (statusData) {
        turnNumberSpan.textContent = statusData.current_turn ?? 'N/A';
    } else {
        turnNumberSpan.textContent = 'Error';
    }
}

// Function to update scenario display
function updateScenarioDisplay(scenarioData) {
    if (scenarioData) {
        currentScenarioName = scenarioData.scenario_name; // Update global track
        scenarioNameSpan.textContent = scenarioData.scenario_name ?? 'None Loaded';
        scenarioDescSpan.textContent = scenarioData.description ?? 'N/A';
        // --- CORRECTED CHECK ---
        // Check scenarioData.scenario_name, not a potentially undefined global 'scenarioName'
        if(scenarioData.scenario_name && scenarioSelect.querySelector(`option[value="${scenarioData.scenario_name}"]`)) {
            scenarioSelect.value = scenarioData.scenario_name;
        }
        // --- END CORRECTION ---
    } else {
        // ... (error handling as before) ...
        scenarioNameSpan.textContent = 'Error';
        scenarioDescSpan.textContent = '';
        currentScenarioName = null; // Reset global track on error
    }
}

// Function to update the agent list
function updateAgentList(agents) {
    agentListUl.innerHTML = ''; // Clear existing list
    if (agents && agents.length > 0) {
        agents.forEach(agent => {
            const li = document.createElement('li');
            // TODO: Add click handler later to show full agent details
            li.textContent = `${agent.name || agent.node_id} (${agent.node_id})`;
            li.dataset.agentId = agent.node_id;
            agentListUl.appendChild(li);
        });
    } else if (Array.isArray(agents)) {
         const li = document.createElement('li');
         li.textContent = 'No agents registered.';
         li.style.fontStyle = 'italic';
         agentListUl.appendChild(li);
    }
    else {
        const li = document.createElement('li');
        li.textContent = 'Error loading agents.';
        li.style.color = '#ce9178';
        agentListUl.appendChild(li);
    }
}

// Function to update location description display
function updateLocationDisplay(text) {
    locationDescriptionPre.textContent = text ?? 'Error fetching location.';
}


// --- WebSocket Functions ---
function connectWebSocket() {
    if (socket && socket.readyState === WebSocket.OPEN) {
        console.log("WebSocket already open.");
        return;
    }
    const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${wsProtocol}//${window.location.host}/ws/events`;

    logOutput(`Connecting WebSocket to ${wsUrl}...`, 'info');
    socket = new WebSocket(wsUrl);

    socket.onopen = (event) => {
        logOutput('WebSocket connection established.', 'info');
        console.log('WebSocket open:', event);
    };

    socket.onmessage = (event) => {
        try {
            const messageData = JSON.parse(event.data);
            console.log('WebSocket message received:', messageData);
            handleWebSocketMessage(messageData);
        } catch (error) {
            logOutput(`Error parsing WebSocket message: ${error}`, 'error');
            console.error('WebSocket message parse error:', error, 'Data:', event.data);
        }
    };

    socket.onerror = (event) => {
        logOutput('WebSocket error occurred. Check console.', 'error');
        console.error('WebSocket error:', event);
    };

    socket.onclose = (event) => {
        logOutput(`WebSocket connection closed. Code: ${event.code}. Reason: ${event.reason || 'N/A'}`, event.wasClean ? 'info' : 'error');
        console.log('WebSocket closed:', event);
        socket = null;
        // Optional: Implement robust reconnection logic here if needed
    };
}

function handleWebSocketMessage(message) {
    const eventType = message.event_type;
    const payload = message.payload;

    if (!eventType || payload === undefined) { // Check if payload exists, even if null
        logOutput(`Received malformed WebSocket message: ${JSON.stringify(message)}`, 'error');
        return;
    }

    logOutput(`EVENT: ${eventType}`, 'event');

    // Handle specific events to update UI
    switch (eventType) {
        case 'TURN_START':
        case 'TURN_END':
            if (payload && payload.turn !== undefined) {
                 turnNumberSpan.textContent = payload.turn;
            }
            break;
        case 'AGENT_SAID':
            if (payload) {
                logOutput(`${payload.agent_id || 'Unknown'}: ${payload.message || '...'}`, 'dialogue');
            }
            break;
        case 'ENTITY_EXAMINED':
            if (payload) {
                 logOutput(`${payload.agent_id} examines ${payload.target_id}: "${payload.description}"`, 'info');
                 // Could update a dedicated "examine result" panel here instead of log
            }
            break;
        case 'ITEM_PICKED_UP':
            if(payload) {
                 logOutput(`${payload.agent_id} picked up ${payload.item_id}.`, 'info');
                 // Optimistically update UI or trigger API refresh
                 fetchAgents(); // Refresh agent list/status which includes inventory
                 fetchInitialLook(); // Refresh location view (item gone)
            }
            break;
        case 'ITEM_DROPPED':
            if(payload) {
                 logOutput(`${payload.agent_id} dropped ${payload.item_id}.`, 'info');
                 fetchAgents(); // Refresh agent list/status
                 fetchInitialLook(); // Refresh location view (item appears)
            }
            break;
        case 'CHEST_UNLOCKED': // Example custom event
            if(payload) {
                 logOutput(`${payload.agent_id} unlocked ${payload.target_id} with ${payload.item_id}!`, 'event');
                 fetchInitialLook(); // Refresh location view (chest desc might change)
            }
            break;
        case 'AGENT_ACTION_EXECUTED':
            // Could log summary, or update agent status display if we add one
            console.debug(`Action executed: ${payload?.agent_id} - ${payload?.action_type} (Success: ${payload?.success})`);
            if(payload && !payload.success && payload.error) {
                logOutput(`Action Failed (${payload.agent_id} ${payload.action_type}): ${payload.error}`, 'error');
            }
             // Refresh view after potentially state-changing actions if needed,
             // but specific events above are better targets
             // if (payload.success && (payload.action_type === 'MOVE' || payload.action_type === 'DROP')) {
             //      fetchInitialLook();
             // }
            break;
        case 'SCENARIO_LOADED':
            logOutput(`Scenario loaded via WebSocket: ${payload?.scenario_name} (Success: ${payload?.success})`, payload?.success ? 'info' : 'error');
            // If load successful AND it's different from current, refresh UI fully
            if(payload?.success && payload.scenario_name !== currentScenarioName) {
                initializeUI();
            } else if (!payload?.success){
                 // Maybe just update scenario display to show error?
                 updateScenarioDisplay({ scenario_name: payload?.scenario_name, description: `Load failed: ${payload?.error}` });
            }
            break;
        default:
            console.log("Unhandled event type via WebSocket:", eventType, payload);
    }
}


// --- API Call Functions ---

async function fetchSimulationStatus() {
    try {
        const response = await fetch(`${API_BASE}/simulation/status`);
        if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
        const data = await response.json();
        updateStatusDisplay(data);
    } catch (error) {
        console.error('Error fetching simulation status:', error);
        updateStatusDisplay(null);
        logOutput(`Error fetching simulation status: ${error.message}`, 'error');
    }
}

async function fetchCurrentScenario() {
    try {
        const response = await fetch(`${API_BASE}/scenarios/current`);
        if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
        const data = await response.json();
        updateScenarioDisplay(data);
    } catch (error) {
        console.error('Error fetching current scenario:', error);
        updateScenarioDisplay(null);
        logOutput(`Error fetching current scenario: ${error.message}`, 'error');
    }
}

async function fetchAgents() {
    try {
        const response = await fetch(`${API_BASE}/agents`);
        if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
        const data = await response.json();
        updateAgentList(data);
    } catch (error) {
        console.error('Error fetching agents:', error);
        updateAgentList(null);
        logOutput(`Error fetching agents: ${error.message}`, 'error');
    }
}

async function fetchInitialLook() {
     // Only update display, don't log "Looking around..." to main log
     // locationDescriptionPre.textContent = 'Looking around...';
     try {
         const response = await fetch(`${API_BASE}/command`, {
             method: 'POST',
             headers: { 'Content-Type': 'application/json' },
             body: JSON.stringify({ command_type: 'look', text: 'look' }) // Assuming 'look' maps to LOOK_API now
         });
         if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
         const data = await response.json();
         // Check if the look command was handled successfully by the API
         if(data.status.includes("success")) {
             updateLocationDisplay(data.message);
         } else {
             updateLocationDisplay(`Look failed: ${data.message || data.error || 'Unknown error'}`);
             logOutput(`Look command failed: ${data.message || data.error}`, 'error');
         }
     } catch (error) {
         console.error('Error fetching initial look:', error);
         updateLocationDisplay(null);
         logOutput(`Error fetching initial look: ${error.message}`, 'error');
     }
 }

async function sendCommand(commandText) {
    if (!commandText.trim()) return;
    logOutput(`> ${commandText}`, 'command');
    commandInput.disabled = true;
    sendCommandBtn.disabled = true;

    // Command type detection can remain basic, as the endpoint now handles parsing
    let commandType = "text_input"; // Let endpoint figure it out mostly
    const lowerCmd = commandText.toLowerCase().trim();
    const verb = lowerCmd.split(' ')[0];
    if (verb === 'look') commandType = 'look'; // Send type hint for direct handling
    if (verb === 'inventory' || verb === 'i') commandType = 'inventory'; // Send type hint

    try {
        const response = await fetch(`${API_BASE}/command`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ command_type: commandType, text: commandText })
        });
        if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
        const data = await response.json();

        // Log the immediate response from the API command endpoint
        logOutput(`API Response: ${data.message || 'No message received.'} (Status: ${data.status})`, data.status.includes('error') ? 'error' : 'response');

        // No automatic refresh needed here - rely on WebSocket events for state changes

    } catch (error) {
        console.error('Error sending command:', error);
        logOutput(`Error sending command: ${error.message}`, 'error');
    } finally {
        commandInput.disabled = false;
        sendCommandBtn.disabled = false;
        commandInput.value = '';
        commandInput.focus();
    }
}

async function loadScenario() {
    const scenarioName = scenarioSelect.value;
    if (!scenarioName) {
        loadStatusDiv.textContent = 'Please select a scenario.'; return;
    }
    loadStatusDiv.textContent = `Loading scenario '${scenarioName}'...`;
    loadScenarioBtn.disabled = true; scenarioSelect.disabled = true;
    try {
        const response = await fetch(`${API_BASE}/scenarios/load/${scenarioName}`, { method: 'POST' });
        const data = await response.json();
        if (!response.ok || !data.success) { throw new Error(data.error || `HTTP error! status: ${response.status}`); }
        loadStatusDiv.textContent = data.message || `Scenario '${scenarioName}' loaded.`;
        // Don't call initializeUI here - wait for SCENARIO_LOADED event via WebSocket
    } catch (error) {
        console.error('Error loading scenario:', error);
        // Use the value from the select input, not the undefined variable
        const scenarioValue = scenarioSelect.value;
        loadStatusDiv.textContent = `Error loading scenario: ${error.message}`;
        logOutput(`Error loading scenario ${scenarioValue || 'selected'}: ${error.message}`, 'error'); // Use scenarioValue
    } finally {
         loadScenarioBtn.disabled = false;
         scenarioSelect.disabled = false;
         setTimeout(() => { loadStatusDiv.textContent = ''; }, 5000);
    }
}

// Function to populate scenario dropdown
function populateScenarios() {
    // TODO: Replace with API call: GET /api/v1/scenarios/list
    const scenarios = ['simple_adventure', 'minimal_test']; // Hardcoded for now
    while (scenarioSelect.options.length > 1) { scenarioSelect.remove(1); } // Clear old options
    scenarios.forEach(name => {
        const option = document.createElement('option');
        option.value = name;
        option.textContent = name.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
        scenarioSelect.appendChild(option);
    });
}

// --- Initialization ---
async function initializeUI() {
    logOutput('Initializing UI...', 'info');
    locationDescriptionPre.textContent = 'Fetching initial state...';
    agentListUl.innerHTML = '<li>Fetching agents...</li>';

    populateScenarios(); // Populate dropdown

    // Establish WebSocket connection FIRST
    connectWebSocket();

    // Fetch initial state via REST API
    // Add slight delay to allow WebSocket connection to potentially establish
    await new Promise(resolve => setTimeout(resolve, 100));
    await Promise.all([
        fetchSimulationStatus(),
        fetchCurrentScenario(),
        fetchAgents(),
        fetchInitialLook()
    ]);

    logOutput('UI Initialized.', 'info');
    commandInput.focus();
}

// --- Event Listeners ---
sendCommandBtn.addEventListener('click', () => { sendCommand(commandInput.value); });
commandInput.addEventListener('keypress', (event) => { if (event.key === 'Enter') { sendCommand(commandInput.value); } });
loadScenarioBtn.addEventListener('click', loadScenario);

// --- Run Initialization on Page Load ---
document.addEventListener('DOMContentLoaded', initializeUI);