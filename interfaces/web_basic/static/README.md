```
interfaces/web_basic/static/
├── modules/                # NEW directory for JS modules
│   ├── api.js              # Handles all fetch API calls
│   ├── commands.js         # Handles command input, history, dropdown logic
│   ├── config.js           # Basic configuration constants
│   ├── dom.js              # Centralized DOM element references
│   ├── state.js            # Global state management
│   ├── ui.js               # UI update functions (log, interaction window, etc.)
│   └── websocket.js        # WebSocket connection and message handling
├── main.js                 # NEW main entry point, initializes everything
├── style.css               # Styles remain here
└── script.js               # <<< DELETE THIS FILE after refactoring >>>
```