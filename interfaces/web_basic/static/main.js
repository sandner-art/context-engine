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
    // Listeners that trigger command sending
    if (DOM.commandInput) {
        DOM.commandInput.addEventListener('keydown', CMD.handleCommandInputKeydown);
        DOM.commandInput.addEventListener('focus', UI.showHistoryDropdown);
    }
    if (DOM.sendCommandButton) {
        DOM.sendCommandButton.addEventListener('click', CMD.sendCommand);
    }
    // Listener to hide history dropdown on outside click
    document.addEventListener('click', (event) => {
         if (State.isHistoryDropdownVisible && DOM.commandInputContainer && !DOM.commandInputContainer.contains(event.target)) {
             UI.hideHistoryDropdown();
         }
     });
     // Listener for scenario loading button
     if (DOM.loadScenarioButton && DOM.scenarioSelect) {
         DOM.loadScenarioButton.addEventListener('click', () => {
             const scenarioName = DOM.scenarioSelect.value;
             if (scenarioName) { API.loadScenarioAPI(scenarioName); } // Call API function
             else { UI.addLogMessage("Please select a scenario.", "error"); }
         });
     }
     // Listener for debug toggle
     if (DOM.debugToggleCheckbox) {
          DOM.debugToggleCheckbox.addEventListener('change', function() {
              const newLevel = this.checked ? 'debug' : 'user';
              State.setLogLevel(newLevel); // Update state
              UI.addLogMessage(`Log level set to: ${newLevel}`, 'system-info');
              console.log(`Log level changed to: ${newLevel}`);
          });
      }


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
        API.getActiveAgents(),
        // Initial location display relies on the first AGENT_ENTERED_LOCATION event
    ]);
    console.log("Initial UI fetch results:", results);

    UI.addLogMessage('UI Initialized. Waiting for events...', 'info');
    if (DOM.commandInput) DOM.commandInput.focus();
}

// --- Run Initialization on DOM Ready ---
if (document.readyState === 'loading') { // Handle cases where script loads defer/async
    document.addEventListener('DOMContentLoaded', initializeApp);
} else { // Or run immediately if already loaded
    initializeApp();
}