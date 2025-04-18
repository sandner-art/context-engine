Use PowerShell (or /docs) to test the new endpoints:
Invoke-RestMethod -Method Get -Uri http://127.0.0.1:8000/api/v1/simulation/status
Invoke-RestMethod -Method Get -Uri http://127.0.0.1:8000/api/v1/agents
Invoke-RestMethod -Method Get -Uri http://127.0.0.1:8000/api/v1/agents/player
Invoke-RestMethod -Method Get -Uri http://127.0.0.1:8000/api/v1/agents/npc_goblin
(Optional: Test agent pickup/drop via game logic if possible, then re-run /agents/{agent_id} to see inventory)

Invoke-RestMethod -Method Get -Uri http://127.0.0.1:8000/api/v1/scenarios/available