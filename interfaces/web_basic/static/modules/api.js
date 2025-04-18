// interfaces/web_basic/static/modules/api.js
import { API_BASE } from './config.js';
import { addLogMessage, updateStatusDisplay, updateScenarioInfoDisplay, updateAgentListDisplay, populateScenarioDropdownUI, updateScenarioDropdownSelection, setScenarioControlsEnabled } from './ui.js'; // Assuming ui.js exports these

// --- Generic Fetch Helper ---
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

    console.log(`Fetch API: ${endpoint} (${config.method})`); // Log request start
    try {
        const response = await fetch(`${API_BASE}${endpoint}`, config); // Prepend API_BASE
        if (!response.ok) {
            let errorDetail = `HTTP ${response.status}`;
            let errorBody = null;
            try {
                errorBody = await response.json(); // Try to parse JSON error detail
                errorDetail = errorBody.detail || errorDetail;
            } catch (e) {
                try { // If not JSON, try text
                    const textBody = await response.text();
                    if (textBody) errorDetail += ` - ${textBody}`;
                } catch (textErr) { /* Ignore */ }
            }
            const error = new Error(errorDetail); // Create error object
            error.status = response.status;
            error.body = errorBody;
            throw error; // Throw custom error
        }
        if (response.status === 204) { // Handle No Content
            console.log(`API OK for ${endpoint}: 204 No Content`);
            return null;
        }
        const data = await response.json(); // Parse successful JSON response
        console.log(`API OK for ${endpoint}:`, data); // Log success response
        return data;
    } catch (error) {
        // Log detailed error and re-throw
        console.error(`API Err for ${endpoint}:`, error);
        let displayError = error.message || 'Unknown fetch error';
        // Prepend status code if not already present
        if (error.status && !displayError.includes(`Status: ${error.status}`) && !displayError.includes(`HTTP ${error.status}`)) {
            displayError = `Status ${error.status}: ${displayError}`;
        }
        addLogMessage(`API Error (${endpoint}): ${displayError}`, 'api-error');
        throw error; // Re-throw for calling function to handle if needed
    }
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

// Fetches location node data using KG endpoint - Returns structured data {name, description} or null
export async function getLocationData(locationId) {
    if (!locationId) { addLogMessage("getLocationData: No location ID provided.", "warn"); return null; }
    console.log(`getLocationData: Fetching details for location ID: ${locationId}`);
    try {
        const nodeData = await fetchAPI(`/kg/nodes/${locationId}`);
        console.log(`getLocationData: Raw response for ${locationId}:`, nodeData);
        if (nodeData && nodeData.data) {
             const result = {
                 id: nodeData.node_id || locationId, // <<< Use node_id from response primarily
                 name: nodeData.data.name || locationId,
                 description: nodeData.data.description || "No description available."
             };
             console.log(`getLocationData: Success for ${locationId}. Parsed:`, result);
             return result; // Return object with id, name, desc
        } else {
            const errorMsg = nodeData?.error || `Location node '${locationId}' data missing/invalid.`;
            console.error(`getLocationData: Failed for ${locationId}. Reason: ${errorMsg}`);
            addLogMessage(`Location Fetch Error: ${errorMsg}`, 'api-error'); return null;
        }
    } catch (error) { console.error(`getLocationData: Exception for ${locationId}:`, error); return null; }
}


export async function fetchAndDisplayLocationViaLook() {
    addLogMessage("Looking around (manual)...", "info");
    console.log("Fetching current location view via 'look' command...");
    try {
       // Rely on sendCommandAPI to handle the call and logging
       const response = await sendCommandAPI('look'); // Use the existing command sender

       // Update UI based on the specific response structure of the LOOK_API handler
       if (response?.status === 'processed_look_success' && response?.message) {
            const parts = response.message.split('\n');
            const nameMatch = parts[0].match(/^\[(.*?)\]/);
            const name = nameMatch ? nameMatch[1] : 'Unknown';
            const description = parts.slice(1).join('\n').trim();
            // We don't easily get the location ID from this response string,
            // so we only update name/desc here, hoping the ID state is already correct.
            UI.updateInteractionDisplay(name, description, 'location');
       } else {
           const errorMsg = response?.message || response?.status || 'Unknown look error';
           UI.updateInteractionDisplay('Error', `Could not get location info: ${errorMsg}`, 'error');
           // Don't log API error again, sendCommandAPI already did
       }
   } catch (error) {
       // Error already logged by sendCommandAPI/fetchAPI
       UI.updateInteractionDisplay('Error', `Failed to execute look command.`, 'error');
   }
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
        // Log API acknowledgement immediately
        if (response.success) {
            addLogMessage(`API Ack: Load init OK for '${response.scenario_name}'.`, 'api-success');
            // Actual UI state updates (dropdown selection, status, agents, location)
            // are now primarily driven by WebSocket events (SCENARIO_LOADED, AGENTS_REGISTERED, AGENT_ENTERED_LOCATION)
        } else {
             addLogMessage(`API Error: Load init FAILED for '${scenarioName}': ${response.error||'?'}`, 'api-error');
             setScenarioControlsEnabled(true); // Re-enable on explicit failure
        }
    } catch (error) {
        // Error logged by fetchAPI
        setScenarioControlsEnabled(true); // Re-enable on fetch failure
    }
}

// Sends command to the backend, returns the full API response object or null
export async function sendCommandAPI(commandText) {
     if (!commandText) return null;
     const trimmedCmd = commandText.trim();
     if (!trimmedCmd) return null;

     console.log(`Sending API command: ${trimmedCmd}`);
     const requestBody = { text: trimmedCmd };
     // User intent logging is handled by the caller (sendCommand)
     console.log("Request Body for /command:", JSON.stringify(requestBody));
     try {
        const response = await fetchAPI('/command', { method: 'POST', body: requestBody });
        // Log API outcome here for immediate feedback
        const logType = response.status?.startsWith('error') ? 'api-error' : 'api-success';
        const displayMessage = response.message || response.status || 'Command processed.';
        addLogMessage(`API Response: ${displayMessage}`, logType);
        return response; // Return full response
    } catch (error) {
        // Error already logged by fetchAPI
        addLogMessage(`Failed to execute command '${trimmedCmd}'.`, 'api-error');
        return null; // Return null on error
    }
}