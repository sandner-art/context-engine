// interfaces/web_basic/static/modules/commands.js
import * as DOM from './dom.js';
import * as State from './state.js';
import * as UI from './ui.js';
import * as API from './api.js';
import { MAX_HISTORY } from './config.js';

// --- Keydown Handler for Input ---
export function handleCommandInputKeydown(event) {
    const key = event.key;
    const inputElement = event.target;

    if (State.isHistoryDropdownVisible) { // Handle keys when dropdown is open
        if (key === 'Enter') {
            event.preventDefault();
            if (State.historyIndex >= 0) {
                 // Select the highlighted item from dropdown visually
                 UI.selectHistoryItem(DOM.commandInput.value);
            } else {
                // Just hide dropdown if nothing selected via keys
                UI.hideHistoryDropdown();
            }
            sendCommand(); // Send the command now in the input field
        } else if (key === 'ArrowUp') {
            event.preventDefault();
            UI.updateDropdownSelectionVisual(State.historyIndex - 1); // Move selection up
        } else if (key === 'ArrowDown') {
            event.preventDefault();
            UI.updateDropdownSelectionVisual(State.historyIndex + 1); // Move selection down
        } else if (key === 'Escape') {
            event.preventDefault();
            UI.hideHistoryDropdown();
        } else {
            // Any other key press while dropdown is visible resets selection index
            State.setHistoryIndex(-1);
            UI.clearDropdownSelection();
            // Allow typing to proceed in the input field naturally
        }
    } else { // Handle keys when dropdown is closed (standard arrow key history)
        if (key === 'Enter') {
            event.preventDefault();
            sendCommand();
        } else if (key === 'ArrowUp') {
            event.preventDefault();
            if (State.commandHistory.length > 0) {
                let newIndex = State.historyIndex + 1; // Navigate forward in history (older commands)
                if (newIndex >= State.commandHistory.length) newIndex = State.commandHistory.length - 1;
                State.setHistoryIndex(newIndex);
                inputElement.value = State.commandHistory[State.historyIndex];
                 // Move cursor to end reliably using a timeout
                setTimeout(() => inputElement.selectionStart = inputElement.selectionEnd = inputElement.value.length, 0);
            }
        } else if (key === 'ArrowDown') {
            event.preventDefault();
            if (State.historyIndex >= 0) { // Only decrease if already navigating history
                 let newIndex = State.historyIndex - 1; // Navigate backward (newer commands / clear)
                 State.setHistoryIndex(newIndex);
                 if (State.historyIndex < 0) { inputElement.value = ''; } // Clear when reaching start
                 else { inputElement.value = State.commandHistory[State.historyIndex]; }
                 // Move cursor to end reliably using a timeout
                 setTimeout(() => inputElement.selectionStart = inputElement.selectionEnd = inputElement.value.length, 0);
            }
        } else {
            // Typing resets standard history index too
            State.setHistoryIndex(-1);
        }
    }
}


// --- Send Command (User Action) ---
export async function sendCommand() {
    console.log("sendCommand function called"); // <<< Log entry

    // Use DOM references directly
    if (!DOM.commandInput || !DOM.sendCommandButton) {
        console.error("Command input or send button missing in sendCommand");
        return;
    }
    const commandText = DOM.commandInput.value.trim();
    if (!commandText) {
        console.log("Command text is empty, not sending.");
        return; // Don't send empty commands
    }

    UI.addLogMessage(`> ${commandText}`, 'command');

    // Add to History State
    if (State.commandHistory.length === 0 || State.commandHistory[0] !== commandText) {
        State.commandHistory.unshift(commandText);
        if (State.commandHistory.length > MAX_HISTORY) { State.commandHistory.pop(); }
        // No explicit state setter needed if modifying array in place and referencing State.commandHistory
    }
    State.setHistoryIndex(-1); // Reset history index

    DOM.commandInput.value = ''; // Clear input AFTER getting value and adding to history
    UI.setCommandInputEnabled(false); // <<< Disable input/button
    UI.hideHistoryDropdown(); // Ensure dropdown hidden

    let response = null; // Variable to store response
    try {
        console.log("sendCommand: Before await API.sendCommandAPI"); // <<< Log before await
        response = await API.sendCommandAPI(commandText); // Call the API function
        console.log("sendCommand: After await API.sendCommandAPI, response:", response); // <<< Log after await

        // --- Handle specific UI updates based on direct API response ---
        if (commandText.toLowerCase() === 'look' && response?.status === 'processed_look_success' && response?.message) {
            console.log("Manual Look response handled by sendCommand, updating display.");
            const parts = response.message.split('\n');
            const nameMatch = parts[0].match(/^\[(.*?)\]/);
            const name = nameMatch ? nameMatch[1] : State.currentLocationName; // Use state for fallback
            const description = parts.slice(1).join('\n').trim();
            UI.updateInteractionDisplay(name, description, 'location'); // Update UI
        }
        // Other updates driven by WebSocket events

    } catch (error) {
         console.error("sendCommand: Error occurred during or after sendCommandAPI call:", error);
         // Error message already logged by fetchAPI/sendCommandAPI
    } finally {
        // --- Re-enable input in finally block ---
        console.log("sendCommand: Entering finally block, re-enabling input."); // <<< Log entry into finally
        UI.setCommandInputEnabled(true); // Re-enable input/button using UI function
        if (DOM.commandInput) DOM.commandInput.focus(); // Set focus back
        console.log("sendCommand: Input should be re-enabled."); // <<< Log after re-enabling
    }
}