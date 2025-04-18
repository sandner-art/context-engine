// interfaces/web_basic/static/main.js
import * as DOM from './modules/dom.js';
import * as State from './modules/state.js';
import * as UI from './modules/ui.js';
import * as API from './modules/api.js';
import * as WS from './modules/websocket.js';
import * as CMD from './modules/commands.js';

// --- Main Initialization Function ---
async function initializeApp() {
    UI.addLogMessage('Initializing UI modules...', 'info');

    // --- Setup Event Listeners ---
    if (DOM.commandInput) { DOM.commandInput.addEventListener('keydown', CMD.handleCommandInputKeydown); DOM.commandInput.addEventListener('focus', UI.showHistoryDropdown); } else { console.error("#command-input missing"); }
    if (DOM.sendCommandButton) { DOM.sendCommandButton.addEventListener('click', CMD.sendCommand); } else { console.error("#send-command-button missing"); }
    if (DOM.loadScenarioButton && DOM.scenarioSelect) { DOM.loadScenarioButton.addEventListener('click', () => { const sn=DOM.scenarioSelect.value; if (sn){ API.loadScenarioAPI(sn); } else { UI.addLogMessage("Select scenario.", "error"); } }); } else { console.warn("Scenario controls missing"); }
    if (DOM.debugToggleCheckbox) { DOM.debugToggleCheckbox.addEventListener('change', function() { const level=this.checked?'debug':'user'; State.setLogLevel(level); UI.addLogMessage(`Log level: ${level}`, 'system-info');}); } else { console.warn("Debug toggle missing"); }
    document.addEventListener('click', (event) => { if (State.isHistoryDropdownVisible && DOM.commandInputContainer && !DOM.commandInputContainer.contains(event.target)) { UI.hideHistoryDropdown(); } });


    // --- Initial State Fetching & Setup ---
    if (DOM.interactionWindowDiv) DOM.interactionWindowDiv.textContent = 'Initializing...';
    if (DOM.currentLocationNameH3) DOM.currentLocationNameH3.textContent = 'Current Location: Initializing...';
    if (DOM.agentListUl) DOM.agentListUl.innerHTML = '<li>Initializing...</li>';

    WS.connectWebSocket(); // Establish WebSocket connection

    // Populate dropdown first, then fetch other state.
    await API.getAvailableScenarios(); // Populates dropdown & calls API.getCurrentScenario inside

    // Fetch other initial states.
    const results = await Promise.allSettled([
        API.getSimulationStatus(),
        API.getActiveAgents()
        // Initial location display is now triggered by the SCENARIO_LOADED WebSocket event handler sending 'look'
    ]);
    console.log("Initial UI fetch results:", results);

    UI.addLogMessage('UI Initialized. Waiting for scenario load confirmation...', 'info');
    if (DOM.commandInput) DOM.commandInput.focus();
}

// --- Run Initialization on DOM Ready ---
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initializeApp);
} else {
    initializeApp();
}