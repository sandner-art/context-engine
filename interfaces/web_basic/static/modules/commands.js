// interfaces/web_basic/static/modules/commands.js
import * as DOM from './dom.js';
import * as State from './state.js';
import * as UI from './ui.js';
import * as API from './api.js';
import { MAX_HISTORY } from './config.js';

// --- Keydown Handler ---
export function handleCommandInputKeydown(event) {
    const key = event.key;
    const inputElement = event.target;

    if (State.isHistoryDropdownVisible) { // Handle keys when dropdown is open
        if (key === 'Enter') {
            event.preventDefault();
            if (State.historyIndex >= 0) { UI.selectHistoryItem(DOM.commandInput.value); }
             else { UI.hideHistoryDropdown(); }
            sendCommand(); // Send current input value
        } else if (key === 'ArrowUp') { event.preventDefault(); UI.updateDropdownSelectionVisual(State.historyIndex - 1); }
        else if (key === 'ArrowDown') { event.preventDefault(); UI.updateDropdownSelectionVisual(State.historyIndex + 1); }
        else if (key === 'Escape') { event.preventDefault(); UI.hideHistoryDropdown(); }
        else { State.setHistoryIndex(-1); UI.clearDropdownSelection(); } // Typing resets selection
    } else { // Handle keys when dropdown is closed (standard arrow key history)
        if (key === 'Enter') { event.preventDefault(); sendCommand(); }
        else if (key === 'ArrowUp') {
            event.preventDefault();
            if (State.commandHistory.length > 0) {
                let newIndex = State.historyIndex + 1; // Navigate forward in history (older commands)
                if (newIndex >= State.commandHistory.length) newIndex = State.commandHistory.length - 1;
                State.setHistoryIndex(newIndex);
                inputElement.value = State.commandHistory[State.historyIndex];
                setTimeout(() => inputElement.selectionStart = inputElement.selectionEnd = inputElement.value.length, 0);
            }
        } else if (key === 'ArrowDown') {
            event.preventDefault();
            if (State.historyIndex >= 0) { // Only decrease if already navigating history
                 let newIndex = State.historyIndex - 1; // Navigate backward (newer commands / clear)
                 State.setHistoryIndex(newIndex);
                 if (State.historyIndex < 0) { inputElement.value = ''; } // Clear when reaching start
                 else { inputElement.value = State.commandHistory[State.historyIndex]; }
                 setTimeout(() => inputElement.selectionStart = inputElement.selectionEnd = inputElement.value.length, 0);
            }
        } else { State.setHistoryIndex(-1); } // Typing resets standard history index too
    }
}

// --- Send Command (User Action) ---
export async function sendCommand() {
    if (!DOM.commandInput || !DOM.sendCommandButton) return;
    const commandText = DOM.commandInput.value.trim();
    if (!commandText) return;

    // Add to History state
    if (State.commandHistory.length === 0 || State.commandHistory[0] !== commandText) {
        State.commandHistory.unshift(commandText);
        if (State.commandHistory.length > MAX_HISTORY) { State.commandHistory.pop(); }
        State.setCommandHistory(State.commandHistory); // Update state array reference if needed by reactivity
    }
    State.setHistoryIndex(-1); // Reset history index

    DOM.commandInput.value = ''; // Clear input AFTER processing
    UI.setCommandInputEnabled(false); // Disable input using UI function
    UI.hideHistoryDropdown(); // Ensure dropdown hidden

    // Call the API function
    const response = await API.sendCommandAPI(commandText);

    // Handle specific UI updates based on the *direct* response of certain commands
     if (commandText.toLowerCase() === 'look' && response?.status === 'processed_look_success' && response?.message) {
        console.log("Manual Look response handled by sendCommand, updating display.");
        const parts = response.message.split('\n');
        const nameMatch = parts[0].match(/^\[(.*?)\]/);
        const name = nameMatch ? nameMatch[1] : State.currentLocationName;
        const description = parts.slice(1).join('\n').trim();
        UI.updateInteractionDisplay(name, description, 'location');
    }
    // Other updates are handled via WebSocket events

    UI.setCommandInputEnabled(true); // Re-enable input
    if (DOM.commandInput) DOM.commandInput.focus(); // Set focus back
}