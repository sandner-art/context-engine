// interfaces/web_basic/static/modules/ui.js
import * as DOM from './dom.js';
import * as State from './state.js';
// No command import needed here anymore

// --- Logging ---
export function addLogMessage(message, type = 'info') {
    if (!DOM.logOutputDiv) { console.error("Log output element not found!"); return; }
    const logEntry = document.createElement('div');
    logEntry.classList.add('log-entry', `log-${type}`);
    const timestamp = new Date().toLocaleTimeString();
    const tsSpan = document.createElement('span'); tsSpan.className = 'log-timestamp'; tsSpan.textContent = `[${timestamp}] `; logEntry.appendChild(tsSpan);
    const msgSpan = document.createElement('span'); msgSpan.textContent = message; logEntry.appendChild(msgSpan);
    DOM.logOutputDiv.appendChild(logEntry);
    DOM.logOutputDiv.scrollTop = DOM.logOutputDiv.scrollHeight;
}

// --- Interaction Window Update ---
export function updateInteractionDisplay(locationName, description, type = 'location') {
    const nameToShow = locationName || 'Unknown';
    const descriptionToShow = description || "You see nothing further of note.";

    // <<< Add specific logging for this function call >>>
    console.log(`UI: updateInteractionDisplay called with Name='${nameToShow}', Desc='${descriptionToShow.substring(0, 30)}...', Type='${type}'`);

    // Update H3
    if (DOM.currentLocationNameH3) {
        console.log(`UI: Updating H3 to: Current Location: ${nameToShow}`);
        DOM.currentLocationNameH3.textContent = `Current Location: ${nameToShow}`;
        State.setLocationName(nameToShow); // Update state tracker
    } else { console.warn("UI: #current-location-name missing"); }

    // Update Interaction Window Div
    if (DOM.interactionWindowDiv) {
        console.log(`UI: Preparing to update interaction div. Description type: ${typeof descriptionToShow}, Content snippet: "${descriptionToShow.substring(0, 50)}..."`); // <<< Log description type and content
        try {
            DOM.interactionWindowDiv.innerHTML = ''; // Clear previous
            const contentElement = document.createElement('div');
            contentElement.className = `interaction-${type}`;
            const formattedDescription = descriptionToShow.replace(/\n/g, '<br>'); // Format description
            console.log(`UI: Setting innerHTML for interaction div with formatted content.`); // <<< Log before setting
            contentElement.innerHTML = formattedDescription; // Set new content
            DOM.interactionWindowDiv.appendChild(contentElement);
            console.log(`UI: Successfully updated interaction div.`); // <<< Log after setting
        } catch (error) {
            console.error(`UI: Error setting innerHTML for interaction window:`, error); // <<< Log potential error during update
             DOM.interactionWindowDiv.innerHTML = '<div class="interaction-error">Error displaying description.</div>'; // Show error in UI
        }
    } else { console.error("UI: #interaction-window missing"); }
    console.log(`UI: updateInteractionDisplay finished for ${nameToShow}.`); // Log finish
}

// --- Status Bar Updates ---
export function updateStatusDisplay(statusData) {
     if (DOM.simulationStatusSpan && statusData) {
        DOM.simulationStatusSpan.textContent = `Status: ${statusData.is_running ? 'Running' : 'Stopped'} | Turn: ${statusData.current_turn ?? '?'}`;
    } else if (DOM.simulationStatusSpan) {
        DOM.simulationStatusSpan.textContent = "Status: Error";
    }
}

export function updateScenarioInfoDisplay(scenarioData) {
    const name = scenarioData?.scenario_name;
    State.setScenarioName(name); // Update state
    if (DOM.scenarioInfoSpan && scenarioData) {
        DOM.scenarioInfoSpan.textContent = `Scenario: ${name || 'None'}`;
    } else if (DOM.scenarioInfoSpan) {
        DOM.scenarioInfoSpan.textContent = "Scenario: Error";
    }
     // Update dropdown selection visualization
     updateScenarioDropdownSelection();
}

// --- Agent List Update ---
export function updateAgentListDisplay(agents) {
    if (!DOM.agentListUl) return;
    DOM.agentListUl.innerHTML = '';
    if (agents && Array.isArray(agents) && agents.length > 0) {
        agents.forEach(agent => { const li=document.createElement('li'); li.textContent=`${agent.name||agent.node_id} (${agent.node_id})`; li.dataset.agentId=agent.node_id; /* TODO: Click handler */ DOM.agentListUl.appendChild(li); });
    } else { DOM.agentListUl.innerHTML = '<li>No agents registered.</li>'; }
}

// --- Scenario Dropdown UI Logic ---
export function populateScenarioDropdownUI(scenarios) {
    if (!DOM.scenarioSelect || !DOM.loadScenarioButton) { console.error("Scenario select/btn missing."); return false; }
    const sel = DOM.scenarioSelect; const btn = DOM.loadScenarioButton;
    sel.innerHTML = ''; // Clear loading/previous
    if (scenarios && Array.isArray(scenarios) && scenarios.length > 0) {
        const def=document.createElement('option'); def.value=""; def.textContent="-- Select --"; sel.appendChild(def);
        scenarios.forEach(n=>{const o=document.createElement('option');o.value=n;o.textContent=n;sel.appendChild(o);});
        sel.disabled=false; btn.disabled=false;
        console.log("Populated dropdown UI:", scenarios);
        return true; // Indicate success
    } else {
        const o=document.createElement('option');o.value="";o.textContent="None found";sel.appendChild(o); console.warn("No scenarios available for dropdown.");
        sel.disabled = true; btn.disabled = true; // Keep disabled
        return false; // Indicate failure/empty
    }
}

export function updateScenarioDropdownSelection() {
    // Update dropdown selection based on State.currentScenarioName
    if (State.currentScenarioName && DOM.scenarioSelect?.options.length > 1) {
        let found = false;
        for (let i = 0; i < DOM.scenarioSelect.options.length; i++) {
            if (DOM.scenarioSelect.options[i].value === State.currentScenarioName) {
                DOM.scenarioSelect.selectedIndex = i;
                found = true;
                console.log(`Set dropdown selection visual: ${State.currentScenarioName}`);
                break;
            }
        }
        if (!found) console.warn(`Scenario '${State.currentScenarioName}' not in dropdown options.`);
    }
}

export function setScenarioControlsEnabled(enabled) {
     if (DOM.loadScenarioButton) DOM.loadScenarioButton.disabled = !enabled;
     if (DOM.scenarioSelect) DOM.scenarioSelect.disabled = !enabled;
}


// --- Command History Dropdown UI Logic ---
export function populateHistoryDropdown() {
    if (!DOM.historyDropdown) return;
    DOM.historyDropdown.innerHTML = '';
    if (State.commandHistory.length === 0) { const n=document.createElement('div');n.textContent="(No history)";n.style.cssText='padding:5px 10px;font-style:italic;color:#888;';DOM.historyDropdown.appendChild(n); return; }
    State.commandHistory.forEach((cmd, idx) => { const i=document.createElement('div');i.classList.add('history-item');i.textContent=cmd;i.dataset.index=idx;i.addEventListener('mousedown',(e)=>{e.preventDefault();selectHistoryItem(cmd);});DOM.historyDropdown.appendChild(i);});
}

export function showHistoryDropdown() {
    if (!DOM.historyDropdown || State.isHistoryDropdownVisible) return;
    console.log("Show history dropdown UI");
    populateHistoryDropdown();
    DOM.historyDropdown.classList.add('visible');
    State.setHistoryDropdownVisible(true);
    State.setHistoryIndex(-1);
    clearDropdownSelection();
}

export function hideHistoryDropdown() {
    if (!DOM.historyDropdown || !State.isHistoryDropdownVisible) return;
    console.log("Hide history dropdown UI");
    DOM.historyDropdown.classList.remove('visible');
    State.setHistoryDropdownVisible(false);
}

// Function when an item is clicked or selected via Enter from dropdown
export function selectHistoryItem(commandText) {
    if (DOM.commandInput) {
        DOM.commandInput.value = commandText;
        DOM.commandInput.focus();
        setTimeout(() => DOM.commandInput.selectionStart = DOM.commandInput.selectionEnd = DOM.commandInput.value.length, 0);
    }
    hideHistoryDropdown();
    State.setHistoryIndex(-1); // Reset keyboard nav index
}

export function clearDropdownSelection() {
    if (!DOM.historyDropdown) return;
    DOM.historyDropdown.querySelectorAll('.history-item.selected').forEach(el => el.classList.remove('selected'));
}

export function updateDropdownSelectionVisual(newIndex) {
    if (!DOM.historyDropdown || !State.isHistoryDropdownVisible) return;
    const items = DOM.historyDropdown.querySelectorAll('.history-item');
    if (items.length === 0) return;
    clearDropdownSelection();
    // Clamp index: -1 means focus returns to input (conceptually)
    if (newIndex >= items.length) newIndex = items.length - 1;
    if (newIndex < -1) newIndex = -1;
    State.setHistoryIndex(newIndex); // Update state

    if (State.historyIndex >= 0) {
        const selectedItem = items[State.historyIndex];
        selectedItem.classList.add('selected');
        selectedItem.scrollIntoView({ block: 'nearest' });
        if (DOM.commandInput) {
             DOM.commandInput.value = selectedItem.textContent; // Preview
             setTimeout(() => DOM.commandInput.selectionStart = DOM.commandInput.selectionEnd = DOM.commandInput.value.length, 0);
        }
    }
    // If index is -1, we don't revert input value here, user can clear or type
}

// --- Command Input Enable/Disable ---
export function setCommandInputEnabled(enabled) {
    if (DOM.commandInput) DOM.commandInput.disabled = !enabled;
    if (DOM.sendCommandButton) DOM.sendCommandButton.disabled = !enabled;
}