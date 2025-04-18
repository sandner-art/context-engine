// interfaces/web_basic/static/modules/api.js
import { API_BASE } from './config.js';
import { addLogMessage, updateStatusDisplay, updateScenarioInfoDisplay, updateAgentListDisplay, populateScenarioDropdownUI, updateScenarioDropdownSelection, setScenarioControlsEnabled } from './ui.js';

// --- Generic Fetch Helper ---
async function fetchAPI(endpoint, options = {}) {
    // ... (fetchAPI function remains the same as in script.js) ...
    const config = { method: 'GET', headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' }, ...options, headers: { ...options.headers }, };
    if (options.body && ['POST', 'PUT', 'PATCH'].includes(config.method)) { config.body = JSON.stringify(options.body); } else { delete config.body; }
    console.log(`Fetch API: ${endpoint} (${config.method})`);
    try { const response = await fetch(`${API_BASE}${endpoint}`, config); if (!response.ok) { let eD = `HTTP ${response.status}`; let eB=null; try { eB = await response.json(); eD = eB.detail || eD; } catch (e) { try { const t = await response.text(); if(t) eD += ` - ${t}`; } catch(e2){} } const err = new Error(eD); err.status = response.status; err.body = eB; throw err; } if (response.status === 204) return null; const data = await response.json(); console.log(`API OK for ${endpoint}:`, data); return data; }
    catch (error) { console.error(`API Err for ${endpoint}:`, error); let dE = error.message || 'Unknown fetch error'; if (error.status && !dE.includes(`Status: ${error.status}`)) { dE = `Status ${error.status}: ${dE}`; } addLogMessage(`API Error (${endpoint}): ${dE}`, 'api-error'); throw error; }
}

// --- Specific API Call Functions ---
export async function getSimulationStatus() {
    try {
        const data = await fetchAPI('/simulation/status');
        updateStatusDisplay(data); // Update UI on success
    } catch (error) { updateStatusDisplay(null); } // Update UI on error
}

export async function getCurrentScenario() {
     try {
        const data = await fetchAPI('/scenarios/current');
        updateScenarioInfoDisplay(data); // Update UI
    } catch (error) { updateScenarioInfoDisplay(null); }
}

export async function getActiveAgents() {
    try {
        const agents = await fetchAPI('/agents');
        updateAgentListDisplay(agents); // Update UI
    } catch (error) { updateAgentListDisplay(null); }
}

// Fetches location data using KG endpoint
export async function getLocationData(locationId) {
    if (!locationId) return null;
    try {
        const nodeData = await fetchAPI(`/kg/nodes/${locationId}`);
        if (nodeData && nodeData.data) {
             return { // Return structured data
                 name: nodeData.data.name || locationId,
                 description: nodeData.data.description || "No description available."
             };
        } else {
            addLogMessage(`Location Fetch Error: ${nodeData?.error || 'Data missing'}`, 'api-error');
            return null;
        }
    } catch (error) { return null; } // Error logged by fetchAPI
}


export async function getAvailableScenarios() {
    console.log("Fetching available scenarios...");
    try {
        const scenarios = await fetchAPI('/scenarios/available');
        if (populateScenarioDropdownUI(scenarios)) { // Let UI function handle population
            await getCurrentScenario(); // Fetch current to set initial selection
        }
    } catch (error) { populateScenarioDropdownUI(null); } // Handle error in UI function
}


export async function loadScenarioAPI(scenarioName) {
    addLogMessage(`Loading scenario: ${scenarioName}...`, 'api-call');
    setScenarioControlsEnabled(false); // Disable controls
    try {
        const response = await fetchAPI(`/scenarios/load/${scenarioName}`, { method: 'POST' });
        if (response.success) {
            addLogMessage(`API Ack: Load init OK for '${response.scenario_name}'.`, 'api-success');
            // Further UI updates happen via WS events
        } else {
             addLogMessage(`API Error: Load init FAILED for '${scenarioName}': ${response.error||'?'}`, 'api-error');
             setScenarioControlsEnabled(true); // Re-enable on explicit failure
        }
    } catch (error) {
        setScenarioControlsEnabled(true); // Re-enable on fetch failure
    }
}

// Sends command, returns response object or null
export async function sendCommandAPI(commandText) {
     if (!commandText) return null;
     console.log(`Sending API command: ${commandText}`);
     const requestBody = { text: commandText };
     addLogMessage(`> ${commandText}`, 'command'); // Log user intent here
     console.log("Request Body for /command:", JSON.stringify(requestBody));
     try {
        const response = await fetchAPI('/command', { method: 'POST', body: requestBody });
        const logType = response.status?.startsWith('error') ? 'api-error' : 'api-success';
        const displayMessage = response.message || response.status || 'Command processed.';
        addLogMessage(`API Response: ${displayMessage}`, logType); // Log API outcome
        return response; // Return full response
    } catch (error) {
        addLogMessage(`Failed to execute command '${commandText}'.`, 'api-error');
        return null; // Return null on error
    }
}