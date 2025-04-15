**2. PowerShell API Test Commands**

Yes, you run these in a *separate* PowerShell window while your API server (`python -m context_engine.api.main`) is running in its own terminal.

Here are the commands again for convenience:

*   **Health Check:**
    ```powershell
    Invoke-RestMethod -Method Get -Uri http://127.0.0.1:8000/health
    ```
*   **Get Player Node:**
    ```powershell
    Invoke-RestMethod -Method Get -Uri http://127.0.0.1:8000/api/v1/kg/nodes/player
    ```
*   **Get Player Neighbors (Should now exclude Memory):**
    ```powershell
    Invoke-RestMethod -Method Get -Uri http://127.0.0.1:8000/api/v1/kg/nodes/player/neighbors
    ```
*   **Find Item Nodes:**
    ```powershell
    $bodyNodes = @{ conditions = @{ type = "Item" } } | ConvertTo-Json -Depth 5
    Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/kg/nodes/find -ContentType "application/json" -Body $bodyNodes
    ```
*   **Find Player Location Edge:**
    ```powershell
    $bodyEdges = @{ conditions = @{ u = "player"; relation_type = "LOCATED_IN" } } | ConvertTo-Json -Depth 5
    Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/kg/edges/find -ContentType "application/json" -Body $bodyEdges
    ```
*   **Look Command (via API):**
    ```powershell
    $bodyCmd = @{ command_type = "look"; text = "look around" } | ConvertTo-Json
    Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/command -ContentType "application/json" -Body $bodyCmd
    ```

Run these one by one and observe the output.

**3. Neo4j Browser Commands**

You are correct, you typically run Cypher queries in the main input bar that usually shows a prompt like `neo4j$ ` or just `$ `.

The `:server status` and `:play start` commands are special "browser commands" for managing the connection or running guided tutorials, respectively. You don't need them for querying your data.

**Commands to Run in Neo4j Browser:**

After starting your API server and letting the simulation run for a few turns (15-30 seconds should be plenty):

1.  **Clear Previous Results (Optional):** Click the "Clear" button (often looks like a trash can or X) in the query result pane if you have old results displayed.
2.  **Check for ALL Nodes:** See what nodes have been created.
    ```cypher
    MATCH (n) RETURN n LIMIT 50
    ```
    *   *(Switch to the "Graph" view in the results pane to visualize)*
3.  **Check Specifically for Memory Nodes:** This is the crucial check.
    ```cypher
    MATCH (m:Memory) RETURN m LIMIT 25
    ```
    *   *Do nodes appear now? Do they have the `:Memory` label?*
4.  **Check for Player and Neighbors:** Verify the player node and its connections (excluding memories now, hopefully).
    ```cypher
    MATCH (p:Character {node_id: 'player'})-[r]->(n)
    RETURN p, r, n
    ```
5.  **Check Items in Room:** Verify items are in the starting room (if the player/goblin haven't picked them up yet).
    ```cypher
    MATCH (i:Item)-[:LOCATED_IN]->(loc:Location {node_id: 'start_room'})
    RETURN i, loc
    ```

Run the API tests in PowerShell, let the simulation run a bit, then run these Cypher queries in the Neo4j Browser. Report back what you find, especially for the `MATCH (m:Memory)` query!