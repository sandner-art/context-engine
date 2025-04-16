// interfaces/web_basic/static/script.js

// --- DOM Element References ---
const turnNumberSpan = document.getElementById('turn-number');
const scenarioNameSpan = document.getElementById('scenario-name');
const scenarioDescSpan = document.getElementById('scenario-desc');
const scenarioSelect = document.getElementById('scenario-select'); // Need to populate this later
const loadScenarioBtn = document.getElementById('load-scenario-btn');
const loadStatusDiv = document.getElementById('load-status');
const locationDescriptionPre = document.getElementById('location-description');
const commandInput = document.getElementById('command-input');
const sendCommandBtn = document.getElementById('send-command-btn');
const outputContentPre = document.getElementById('output-content');
const agentListUl = document.getElementById('agent-list');

// --- API Base URL ---
// Assuming API is served from the root and routes are under /api/v1
const API_BASE = '/api/v1';

// --- Helper Functions ---

// Function to add messages to the output log
function logOutput(message, type = 'info') {
    const timestamp = new Date().toLocaleTimeString();
    const logEntry = document.createElement('div');
    logEntry.textContent = `[${timestamp}] ${message}`;
    if (type === 'error') {
        logEntry.style.color = '#ce9178'; // Match error color in CSS
        logEntry.style.fontWeight = 'bold';
    } else if (type === 'command') {
        logEntry.style.color = '#9cdcfe'; // Blueish for commands
        logEntry.style.fontStyle = 'italic';
    } else if (type === 'response') {
        // Default color is fine for responses for now
    }
    // Add to top and scroll
    outputContentPre.insertBefore(logEntry, outputContentPre.firstChild);
    // Simple scroll logic (optional: improve later)
    // outputContentPre.scrollTop = 0;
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
        scenarioNameSpan.textContent = scenarioData.scenario_name ?? 'None Loaded';
        scenarioDescSpan.textContent = scenarioData.description ?? 'N/A';
    } else {
        scenarioNameSpan.textContent = 'Error';
        scenarioDescSpan.textContent = '';
    }
}

// Function to update the agent list
function updateAgentList(agents) {
    agentListUl.innerHTML = ''; // Clear existing list
    if (agents && agents.length > 0) {
        agents.forEach(agent => {
            const li = document.createElement('li');
            // TODO: Add click handler later to show agent details
            li.textContent = `${agent.name || agent.node_id} (${agent.node_id})`;
            li.dataset.agentId = agent.node_id; // Store ID for potential clicks
            agentListUl.appendChild(li);
        });
    } else if (Array.isArray(agents)) { // Check if it's an empty array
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

// Function to update location description
function updateLocationDisplay(commandResponse) {
    if (commandResponse && commandResponse.status.includes("success")) {
        locationDescriptionPre.textContent = commandResponse.message ?? 'Could not get location description.';
    } else if (commandResponse && commandResponse.message) {
        locationDescriptionPre.textContent = `Error: ${commandResponse.message}`;
    }
    else {
         locationDescriptionPre.textContent = 'Error fetching location.';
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
        updateStatusDisplay(null); // Indicate error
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

// Fetch initial "look"
async function fetchInitialLook() {
     locationDescriptionPre.textContent = 'Looking around...';
     try {
         const response = await fetch(`${API_BASE}/command`, {
             method: 'POST',
             headers: { 'Content-Type': 'application/json' },
             body: JSON.stringify({ command_type: 'look', text: 'look' })
         });
         if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
         const data = await response.json();
         updateLocationDisplay(data);
     } catch (error) {
         console.error('Error fetching initial look:', error);
         updateLocationDisplay(null);
         logOutput(`Error fetching initial look: ${error.message}`, 'error');
     }
 }

// Function to send a command
async function sendCommand(commandText) {
    if (!commandText.trim()) return; // Ignore empty commands

    logOutput(`> ${commandText}`, 'command'); // Log user command
    commandInput.disabled = true; // Disable input while processing
    sendCommandBtn.disabled = true;
    locationDescriptionPre.textContent = 'Processing command...'; // Indicate processing

    // Determine command type (simple logic for now)
    // TODO: Improve command parsing (e.g., handle 'go north' as MOVE)
    let commandType = "text_input"; // Default to text input
    const lowerCmd = commandText.toLowerCase().trim();
    const commandParts = lowerCmd.split(' ');
    const verb = commandParts[0];

    if (verb === 'look') {
        commandType = 'look';
    } else if (verb === 'go' || verb === 'move') {
        commandType = 'move'; // Need to extract direction later
    } else if (verb === 'examine' || verb === 'x') {
        commandType = 'examine'; // Need target
    } else if (verb === 'get' || verb === 'take' || verb === 'pickup') {
         commandType = 'pickup'; // Need target
    } else if (verb === 'drop') {
         commandType = 'drop'; // Need target
    } else if (verb === 'use') {
         commandType = 'use'; // Need target and on_target
    }
    // Add more complex parsing here later...

    try {
        const response = await fetch(`${API_BASE}/command`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ command_type: commandType, text: commandText }) // Send original text
        });
        if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
        const data = await response.json();

        logOutput(`${data.message || 'No message received.'}`, 'response');

        // Update location display ONLY if the command was 'look' and successful
        if (commandType === 'look' && data.status.includes("success")) {
             updateLocationDisplay(data);
        } else {
             // If it wasn't 'look', maybe refresh location after a short delay?
             // Or wait for WebSocket push (future)
             // For now, just fetch look again after other commands
             await new Promise(resolve => setTimeout(resolve, 200)); // Small delay
             await fetchInitialLook(); // Refresh view after action
        }
         // Refresh status and agents after any command
        await fetchSimulationStatus();
        await fetchAgents();


    } catch (error) {
        console.error('Error sending command:', error);
        logOutput(`Error sending command: ${error.message}`, 'error');
        // Still try to refresh location on error
        await fetchInitialLook();
    } finally {
        commandInput.disabled = false; // Re-enable input
        sendCommandBtn.disabled = false;
        commandInput.value = ''; // Clear input
        commandInput.focus();
    }
}

// Function to load a scenario
async function loadScenario() {
    const scenarioName = scenarioSelect.value;
    if (!scenarioName) {
        loadStatusDiv.textContent = 'Please select a scenario.';
        return;
    }

    loadStatusDiv.textContent = `Loading scenario '${scenarioName}'...`;
    loadScenarioBtn.disabled = true;
    scenarioSelect.disabled = true;

    try {
        const response = await fetch(`${API_BASE}/scenarios/load/${scenarioName}`, { method: 'POST' });
        const data = await response.json();

        if (!response.ok || !data.success) {
             throw new Error(data.error || `HTTP error! status: ${response.status}`);
        }

        loadStatusDiv.textContent = data.message || `Scenario '${scenarioName}' loaded.`;
        logOutput(`Loaded scenario: ${scenarioName}`, 'info');

        // Refresh UI after successful load
        await new Promise(resolve => setTimeout(resolve, 500)); // Give server time to restart/load
        await initializeUI(); // Re-fetch all initial data

    } catch (error) {
        console.error('Error loading scenario:', error);
        loadStatusDiv.textContent = `Error loading scenario: ${error.message}`;
        logOutput(`Error loading scenario ${scenarioName}: ${error.message}`, 'error');
    } finally {
         loadScenarioBtn.disabled = false;
         scenarioSelect.disabled = false;
         // Clear status message after a delay
         setTimeout(() => { loadStatusDiv.textContent = ''; }, 5000);
    }
}

// Function to populate scenario dropdown (basic example - assumes known dirs)
// TODO: Fetch available scenarios from an API endpoint later
function populateScenarios() {
    // Hardcoded for now - replace with API call when available
    const scenarios = ['simple_adventure', 'minimal_test'];
    scenarios.forEach(name => {
        const option = document.createElement('option');
        option.value = name;
        option.textContent = name.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase()); // Basic formatting
        scenarioSelect.appendChild(option);
    });
}


// --- Initialization ---
async function initializeUI() {
    logOutput('Initializing UI...');
    locationDescriptionPre.textContent = 'Fetching initial state...';
    agentListUl.innerHTML = '<li>Fetching agents...</li>'; // Clear previous state

    // Populate scenario dropdown (static for now)
    // Clear existing options except the placeholder
    while (scenarioSelect.options.length > 1) {
        scenarioSelect.remove(1);
    }
    populateScenarios();


    // Fetch initial data in parallel
    await Promise.all([
        fetchSimulationStatus(),
        fetchCurrentScenario(),
        fetchAgents(),
        fetchInitialLook() // Get initial location view
    ]);
    logOutput('UI Initialized.');
    commandInput.focus();
}

// --- Event Listeners ---
sendCommandBtn.addEventListener('click', () => {
    sendCommand(commandInput.value);
});

commandInput.addEventListener('keypress', (event) => {
    if (event.key === 'Enter') {
        sendCommand(commandInput.value);
    }
});

loadScenarioBtn.addEventListener('click', loadScenario);

// --- Run Initialization on Page Load ---
document.addEventListener('DOMContentLoaded', initializeUI);