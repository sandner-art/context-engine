// interfaces/web_basic/static/modules/websocket.js
import * as State from './state.js';
import * as UI from './ui.js';
import * as API from './api.js'; // Import API functions

export function connectWebSocket() {
    if (State.socket && (State.socket.readyState === WebSocket.OPEN || State.socket.readyState === WebSocket.CONNECTING)) {
        console.log("WS already open/connecting."); return;
    }
    // Determine ws protocol based on http protocol
    const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${wsProtocol}//${window.location.host}/ws/events`; // Use current host
    UI.addLogMessage(`Connecting WS: ${wsUrl}...`, 'info');
    try {
        const ws = new WebSocket(wsUrl);
        ws.onopen = (e) => {
            console.log("WS open:", e);
            UI.addLogMessage("WS connected.", "success");
            State.setSocket(ws); // Update state only when actually open
        };
        ws.onmessage = (e) => {
            try {
                const m = JSON.parse(e.data);
                handleWebSocketMessage(m); // Pass parsed message to handler
            } catch (err) {
                console.error("WS parse err:", err, "Data:", e.data);
                UI.addLogMessage(`Non-JSON WS: ${e.data}`, 'warn');
            }
        };
        ws.onerror = (e) => {
            console.error("WS error:", e);
            UI.addLogMessage("WS error.", "error");
            if (State.socket === ws) State.setSocket(null); // Clear state if this connection errored
        };
        ws.onclose = (e) => {
            console.log("WS closed:", e);
            UI.addLogMessage(`WS closed (Code: ${e.code}, Reason: "${e.reason || 'N/A'}").`, e.wasClean ? 'warn' : 'error');
            if (State.socket === ws) State.setSocket(null); // Clear state if this connection closed
            // Optional: Reconnect logic
            // setTimeout(connectWebSocket, 5000);
        };
    } catch (err) {
        console.error("WS create err:", err);
        UI.addLogMessage(`WS init failed: ${err}`, "error");
        State.setSocket(null);
    }
}

// Main handler for incoming WS messages
function handleWebSocketMessage(message) {
    const { event_type, payload } = message;

    // Handle Debug Logging Separately
    if (State.currentLogLevel === 'debug') {
        try { UI.addLogMessage(`DEBUG: ${event_type} | ${JSON.stringify(payload, null, 2)}`, 'debug-event'); }
        catch (e) { UI.addLogMessage(`DEBUG: ${event_type} | (Stringify Error)`, 'debug-event'); }
        return;
    }

    // Handle User-Friendly Logging and UI Updates
    console.log(`Handling WS Event: ${event_type}`, payload);
    let logMsg = null; let logType = 'event';

    switch (event_type) {
        case 'TURN_START':
            logMsg = `--- Turn ${payload.turn} Start ---`; logType = 'turn-marker';
            API.getSimulationStatus(); // Update status bar
            break;
        case 'AGENT_SAID':
            logMsg = `${payload.agent_id}: "${payload.message}"`; logType = 'speech';
            break;
        case 'AGENT_ACTION_EXECUTED':
            if (!payload.success) {
                logMsg = `Action Failed (${payload.agent_id} ${payload.action_type}): ${payload.error || '?'}`;
                if (payload.details?.error) logMsg += ` (${payload.details.error})`;
                logType = 'action-error';
            } else { // Log specific successes
                if (payload.action_type === 'PICKUP') {
                    logMsg = `${payload.agent_id} picked up ${payload.details?.target_id || 'item'}.`; logType = 'action-success';
                    if (payload.agent_id === State.currentPlayerId) API.getActiveAgents(); // Refresh inventory implicitly
                } else if (payload.action_type === 'DROP') {
                    logMsg = `${payload.agent_id} dropped ${payload.details?.target_id || 'item'}.`; logType = 'action-success';
                    if (payload.agent_id === State.currentPlayerId) API.getActiveAgents(); // Refresh inventory
                    // Refresh location view shortly after item is dropped there, using known location ID state
                    // <<< FIX: Use State.currentLocationId >>>
                    console.log(`DROP event: Refreshing view for location ID: ${State.currentLocationId}`); // Log ID being used
                    setTimeout(() => API.getLocationData(State.currentLocationId).then(d => {
                        if (d) {
                             console.log("DROP event: Got location data after drop, updating display.");
                             UI.updateInteractionDisplay(d.name, d.description, 'location', d.id); // Pass ID back
                        } else {
                             console.error(`DROP event: Failed to get location data for ${State.currentLocationId} after drop.`);
                        }
                    }), 100);
                } else if (payload.action_type === 'USE') {
                    logMsg = `${payload.agent_id} used ${payload.parameters?.target_id || 'item'} on ${payload.parameters?.on_target_id || 'target'}. Outcome: ${payload.details?.outcome || '?'}`; logType = 'action-success';
                }
            }
            break;
        case 'CHEST_UNLOCKED':
             logMsg = `${payload.agent_id} unlocked ${payload.target_id}!`; logType = 'world-event';
             // Refresh view using known location ID state
             // <<< FIX: Use State.currentLocationId >>>
             console.log(`CHEST_UNLOCKED event: Refreshing view for location ID: ${State.currentLocationId}`); // Log ID being used
             setTimeout(() => API.getLocationData(State.currentLocationId).then(d => {
                 if (d) {
                    console.log("CHEST_UNLOCKED event: Got location data after unlock, updating display.");
                    UI.updateInteractionDisplay(d.name, d.description, 'location', d.id); // Pass ID back
                 } else {
                     console.error(`CHEST_UNLOCKED event: Failed to get location data for ${State.currentLocationId} after unlock.`);
                 }
             }), 100);
             break;
        case 'ENTITY_EXAMINED':
             logMsg = `${payload.agent_id} examined ${payload.target_id}.`; logType = 'action-success'; // Keep log simple
             if (payload.agent_id === State.currentPlayerId) {
                 console.log("Player examined, updating interaction window via WS.");
                 // Update view directly from payload; Pass current location ID state for consistency
                 UI.updateInteractionDisplay(payload.target_id, payload.description, 'examine', State.currentLocationId);
             }
             break;
        case 'AGENT_ENTERED_LOCATION':
             logMsg = `${payload.agent_id} entered ${payload.location_id}.`;
             if (payload.agent_id === State.currentPlayerId) {
                 UI.addLogMessage("You entered a new area.", "info");
                 console.log(`Player entered ${payload.location_id}, fetching details via WS.`);
                 // Fetch details for the specific location ID from the event
                 // Use API function to fetch and then UI function to display, passing the NEW location ID
                 // Add slight delay to allow backend transaction potentially
                 setTimeout(() => API.getLocationData(payload.location_id).then(data => { // <<< Use payload.location_id
                     // <<< Check if data is valid before updating >>>
                     if (data && data.id && data.name) {
                         console.log(`AGENT_ENTERED_LOCATION: Got location data for ${data.id}, updating display.`);
                         // <<< Pass data.id to update the state >>>
                         UI.updateInteractionDisplay(data.name, data.description, 'location', data.id);
                     } else {
                         console.error(`AGENT_ENTERED_LOCATION: Failed to get valid location data for ${payload.location_id} after move.`);
                         UI.addLogMessage(`Error updating view after moving to ${payload.location_id}.`, 'error');
                         // Optionally revert to 'Unknown' or keep old display?
                         UI.updateInteractionDisplay('Error', 'Could not update location view.', 'error', null); // Set ID state to null
                     }
                 }), 150); // Keep delay
             }
             break;
        case 'SCENARIO_LOADED':
            const scenarioName = payload.scenario_name || 'Unknown'; const success = payload.success; const errorMsg = payload.error;
            logMsg=`Scenario Load: ${scenarioName} ${success ? 'OK' : 'FAILED'}${errorMsg?` (${errorMsg})`:''}`; logType=success?'system-success':'system-error';
            API.getCurrentScenario(); // Update status bar/dropdown selection
            if (success) {
                UI.setScenarioControlsEnabled(true); // Re-enable controls
                UI.updateInteractionDisplay('Loading...', 'Scenario loaded. Fetching initial view...', 'loading'); // Clear view, show loading

                // <<< TRIGGER AND HANDLE INITIAL LOOK COMMAND HERE >>>
                console.log("Scenario loaded successfully via WS, sending initial 'look' command...");
                 setTimeout(async () => { // Make timeout async
                    // Send the command AND capture the response
                    const response = await API.sendCommandAPI('look');
                     // <<< Log the RAW response message inside the handler >>>
                     console.log("Initial look response received in SCENARIO_LOADED handler:", response);

                     if (response?.status === 'processed_look_success' && response?.message) {
                         const messageContent = response.message; // Get the message string
                         console.log("Parsing initial look message:", messageContent); // Log message before parsing
                         const parts = messageContent.split('\n');
                         const nameMatch = parts[0].match(/^\[(.*?)\]/);
                         const name = nameMatch ? nameMatch[1] : 'Name Error'; // Default to error if parse fails
                         const description = parts.slice(1).join('\n').trim();
                         console.log(`Parsed - Name: ${name}, Desc: ${description.substring(0,30)}...`); // Log parsed results

                         // <<< Directly call UI update with parsed data >>>
                         // We STILL don't have the ID easily from the 'look' response.
                         // Update name/desc, leave ID potentially null until first AGENT_ENTERED event.
                         UI.updateInteractionDisplay(name, description, 'location', null);
                         // TODO: Future: Enhance 'look' API response or agent status API to include location ID.
                     } else {
                          const failReason = response?.message || response?.status || 'Unknown error';
                          console.error("Initial look via sendCommandAPI failed within SCENARIO_LOADED:", failReason); // Log specific failure
                          UI.addLogMessage(`Failed initial look: ${failReason}`, "api-error");
                          UI.updateInteractionDisplay("Error", "Could not get initial location details.", "error");
                     }
                 }, 200); // Short delay

            } else {
                 // Handle scenario load failure
                 UI.setScenarioControlsEnabled(true); // Also re-enable controls on failure
            }
            break; // End SCENARIO_LOADED
        case 'AGENTS_REGISTERED':
            logMsg = `Registered ${payload.count} agents (${payload.type}).`; logType = 'system-info';
            API.getActiveAgents(); // Update agent list
            break;
        default:
            logMsg = `EVENT: ${event_type}`; // Fallback for unhandled events
            console.log("Unhandled WS event type:", event_type, payload);
            break;
    }
    // Log the message if one was generated
    if (logMsg) { UI.addLogMessage(logMsg, logType); }
}