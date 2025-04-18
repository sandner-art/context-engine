// interfaces/web_basic/static/main.js
// ... imports ...
import * as DOM from './modules/dom.js';
import * as State from './modules/state.js';
import * as UI from './modules/ui.js';
import * as API from './modules/api.js'; // Need API module
import * as WS from './modules/websocket.js';
import * as CMD from './modules/commands.js';

async function initializeApp() {
    UI.addLogMessage('Initializing UI modules...', 'info');
    // --- Setup Event Listeners (ensure DOM element vars are correct) ---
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

    // Populate dropdown first
    await API.getAvailableScenarios(); // Populates dropdown & calls updateCurrentScenarioInfo

    // Fetch other initial states
    await Promise.allSettled([
        API.getSimulationStatus(),
        API.getActiveAgents()
        // Current Scenario info already fetched by getAvailableScenarios->updateCurrent...
    ]);

    // --- ** Trigger Initial Look Based on API State ** ---
    // Check the currentScenarioName state variable which should have been set by
    // getAvailableScenarios -> updateCurrentScenarioInfo -> API.getCurrentScenario
    if (State.currentScenarioName && State.currentScenarioName !== 'None loaded') {
        UI.addLogMessage(`Scenario '${State.currentScenarioName}' detected on load. Fetching initial view...`, 'info');
        console.log("Scenario detected via API on init, fetching initial location view...");
        // Use the sendCommandAPI approach for 'look' as it handles response parsing
         setTimeout(async () => {
            const response = await API.sendCommandAPI('look');
             if (response?.status === 'processed_look_success' && response?.message) {
                 console.log("Initial Look response received after init.");
                 const parts = response.message.split('\n');
                 const nameMatch = parts[0].match(/^\[(.*?)\]/);
                 const name = nameMatch ? nameMatch[1] : 'Unknown';
                 const description = parts.slice(1).join('\n').trim();
                 UI.updateInteractionDisplay(name, description, 'location');
             } else {
                  UI.addLogMessage("Failed to get initial location via look command.", "api-error");
                  UI.updateInteractionDisplay("Error", "Could not get initial location.", "error");
             }
         }, 250); // Short delay after other fetches/WS connect attempt
    } else {
         UI.addLogMessage('No scenario loaded initially. Select one to start.', 'info');
         UI.updateInteractionDisplay("N/A", "No scenario loaded.", "error");
    }
    // --- ** End Initial Look Trigger ** ---


    UI.addLogMessage('UI Initialized.', 'info');
    if (DOM.commandInput) DOM.commandInput.focus();
}

// --- Run Initialization on DOM Ready ---
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initializeApp);
} else {
    initializeApp();
}