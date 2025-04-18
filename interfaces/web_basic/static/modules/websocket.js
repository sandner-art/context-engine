// interfaces/web_basic/static/modules/websocket.js
import * as State from './state.js';
import * as UI from './ui.js';
import * as API from './api.js'; // Import API functions if needed by handlers

export function connectWebSocket() {
    if (State.socket && (State.socket.readyState === WebSocket.OPEN || State.socket.readyState === WebSocket.CONNECTING)) {
        console.log("WS already open/connecting."); return;
    }
    const wsUrl = `ws://${window.location.host}/ws/events`;
    UI.addLogMessage(`Connecting WS: ${wsUrl}...`, 'info');
    try {
        const ws = new WebSocket(wsUrl);
        ws.onopen = (e) => { console.log("WS open:", e); UI.addLogMessage("WS connected.", "success"); State.setSocket(ws); };
        ws.onmessage = (e) => { try { const m = JSON.parse(e.data); handleWebSocketMessage(m); } catch (err) { console.error("WS parse err:", err); UI.addLogMessage(`Non-JSON WS: ${e.data}`, 'warn'); } };
        ws.onerror = (e) => { console.error("WS error:", e); UI.addLogMessage("WS error.", "error"); State.setSocket(null); };
        ws.onclose = (e) => { console.log("WS closed:", e); UI.addLogMessage(`WS closed (Code: ${e.code}).`, e.wasClean ? 'warn' : 'error'); State.setSocket(null); };
        // Set socket state immediately? Or only on open? Setting here might be premature.
        // State.setSocket(ws);
    } catch (err) { console.error("WS create err:", err); UI.addLogMessage(`WS init failed: ${err}`, "error"); State.setSocket(null); }
}

function handleWebSocketMessage(message) {
    const { event_type, payload } = message;
    if (State.currentLogLevel === 'debug') { /* ... debug log ... */ try { UI.addLogMessage(`DEBUG: ${event_type} | ${JSON.stringify(payload, null, 2)}`, 'debug-event'); } catch (e) { UI.addLogMessage(`DEBUG: ${event_type} | (Stringify Error)`, 'debug-event'); } return; }
    console.log(`Handling WS Event: ${event_type}`, payload);
    let logMsg = null; let logType = 'event';

    switch (event_type) {
        case 'TURN_START':
            logMsg=`--- Turn ${payload.turn} Start ---`; logType='turn-marker';
            API.getSimulationStatus(); // Call API function to update status UI
            break;
        case 'AGENT_SAID':
            logMsg=`${payload.agent_id}: "${payload.message}"`; logType='speech';
            break;
        case 'AGENT_ACTION_EXECUTED':
            if (!payload.success) { logMsg=`Action Failed (${payload.agent_id} ${payload.action_type}): ${payload.error||'?'}`; if(payload.details?.error)logMsg+=` (${payload.details.error})`; logType='action-error'; }
            else { /* Log specific successes */
                 if(payload.action_type==='PICKUP'){logMsg=`${payload.agent_id} picked up ${payload.details?.target_id||'item'}.`;logType='action-success'; if(payload.agent_id===State.currentPlayerId)API.getActiveAgents();} // Refresh agents for inventory change
                 else if(payload.action_type==='DROP'){logMsg=`${payload.agent_id} dropped ${payload.details?.target_id||'item'}.`;logType='action-success'; if(payload.agent_id===State.currentPlayerId)API.getActiveAgents(); setTimeout(()=>API.getLocationData(State.currentLocationName).then(d => d && UI.updateInteractionDisplay(d.name, d.description)), 50);} // Refresh location view
                 else if(payload.action_type==='USE'){logMsg=`${payload.agent_id} used ${payload.parameters?.target_id||'item'} on ${payload.parameters?.on_target_id||'target'}. Outcome: ${payload.details?.outcome||'?'}`;logType='action-success';}
            }
            break;
        case 'CHEST_UNLOCKED':
             logMsg=`${payload.agent_id} unlocked ${payload.target_id}!`; logType='world-event';
             setTimeout(()=>API.getLocationData(State.currentLocationName).then(d => d && UI.updateInteractionDisplay(d.name, d.description)), 50); // Refresh view
             break;
        case 'ENTITY_EXAMINED':
             logMsg=`${payload.agent_id} examined ${payload.target_id}.`; logType='action-success';
             if (payload.agent_id === State.currentPlayerId) {
                 console.log("Player examined, updating view via WS.");
                 UI.updateInteractionDisplay(payload.target_id, payload.description, 'examine'); // Update view directly from payload
             }
             break;
        case 'AGENT_ENTERED_LOCATION':
             logMsg=`${payload.agent_id} entered ${payload.location_id}.`;
             if (payload.agent_id === State.currentPlayerId) {
                 UI.addLogMessage("You entered a new area.", "info");
                 console.log(`Player entered ${payload.location_id}, fetching details via WS.`);
                 // Use API function to fetch and then UI function to display
                 setTimeout(() => API.getLocationData(payload.location_id).then(data => {
                     if (data) { UI.updateInteractionDisplay(data.name, data.description); }
                 }), 50);
             }
             break;
        case 'SCENARIO_LOADED':
            const name=payload.scenario_name||'Unknown'; const ok=payload.success; const err=payload.error;
            logMsg=`Scenario Load: ${name} ${ok?'OK':'FAILED'}${err?` (${err})`:''}`; logType=ok?'system-success':'system-error';
            API.getCurrentScenario(); // Update status bar/dropdown via API call -> UI update
            if (ok) {
                 UI.setScenarioControlsEnabled(true); // Re-enable controls
                 UI.updateInteractionDisplay('Loading...', 'Waiting for player location...'); // Clear view
            }
            break;
        case 'AGENTS_REGISTERED':
            logMsg=`Registered ${payload.count} agents (${payload.type}).`; logType='system-info';
            API.getActiveAgents(); // Update agent list via API call -> UI update
            break;
        default:
            logMsg = `EVENT: ${event_type}`; break;
    }
    if (logMsg) { UI.addLogMessage(logMsg, logType); }
}