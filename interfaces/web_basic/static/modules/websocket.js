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
    console.log(`Handling WS Event: ${event_type}`, payload); // Keep console log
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
            } else { // Log specific successful actions if needed
                if (payload.action_type === 'PICKUP') {
                    logMsg = `${payload.agent_id} picked up ${payload.details?.target_id || 'item'}.`;
                    logType = 'action-success';
                    if (payload.agent_id === State.currentPlayerId) API.getActiveAgents(); // Refresh player inventory implicitly via agent list
                } else if (payload.action_type === 'DROP') {
                    logMsg = `${payload.agent_id} dropped ${payload.details?.target_id || 'item'}.`;
                    logType = 'action-success';
                    if (payload.agent_id === State.currentPlayerId) API.getActiveAgents(); // Refresh inventory
                    // Refresh location view shortly after item is dropped there
                    setTimeout(() => API.getLocationData(State.currentLocationName).then(d => d && UI.updateInteractionDisplay(d.name, d.description)), 100); // Use current location name state
                } else if (payload.action_type === 'USE') {
                    logMsg = `${payload.agent_id} used ${payload.parameters?.target_id || 'item'} on ${payload.parameters?.on_target_id || 'target'}. Outcome: ${payload.details?.outcome || '?'}`;
                    logType = 'action-success';
                }
            }
            break;
        case 'CHEST_UNLOCKED':
             logMsg = `${payload.agent_id} unlocked ${payload.target_id}!`; logType = 'world-event';
             // Refresh view shortly after chest state changes
             setTimeout(() => API.getLocationData(State.currentLocationName).then(d => d && UI.updateInteractionDisplay(d.name, d.description)), 100); // Use current location name state
             break;
        case 'ENTITY_EXAMINED':
             logMsg = `${payload.agent_id} examined ${payload.target_id}.`; logType = 'action-success'; // Keep log simple
             if (payload.agent_id === State.currentPlayerId) {
                 console.log("Player examined, updating interaction window via WS.");
                 // Use description from payload; use target_id as name placeholder for now
                 UI.updateInteractionDisplay(payload.target_id, payload.description, 'examine');
             }
             break;
        case 'AGENT_ENTERED_LOCATION':
             logMsg = `${payload.agent_id} entered ${payload.location_id}.`;
             if (payload.agent_id === State.currentPlayerId) {
                 UI.addLogMessage("You entered a new area.", "info");
                 console.log(`Player entered ${payload.location_id}, fetching details via WS.`);
                 // Fetch details for the specific location ID from the event
                 // Use a slightly longer delay to allow backend state to potentially settle
                 setTimeout(() => API.getLocationData(payload.location_id).then(data => {
                     if (data) { UI.updateInteractionDisplay(data.name, data.description); }
                 }), 150); // Delay 150ms
             }
             break;
        case 'SCENARIO_LOADED':
            const scenarioName = payload.scenario_name || 'Unknown'; const success = payload.success; const errorMsg = payload.error;
            logMsg = `Scenario Load: ${scenarioName} ${success ? 'OK' : 'FAILED'}${errorMsg ? ` (${errorMsg})` : ''}`;
            logType = success ? 'system-success' : 'system-error';
            API.getCurrentScenario(); // Update status bar & dropdown selection
            if (success) {
                UI.setScenarioControlsEnabled(true); // Re-enable controls
                UI.updateInteractionDisplay('Loading...', 'Waiting for player location event...'); // Clear view, wait for AGENT_ENTERED
            }
            break;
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