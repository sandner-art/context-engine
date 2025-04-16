# context_engine/kg/neo4j/implementation.py

import logging
from typing import Any, Optional, List, Dict, Union, Tuple
# --- Import ABC and abstractmethod ---
from abc import ABC, abstractmethod
# --- End Import ---
from neo4j import AsyncGraphDatabase, AsyncDriver, AsyncSession, Record, Result # Ensure neo4j driver is installed
from neo4j.exceptions import Neo4jError, ServiceUnavailable
import asyncio # For potential retries or async operations
import json # Need json for checking serializability

from ..base import BaseKnowledgeGraph, NodeID, EdgeID, NodeData, EdgeData
# --- Import KGSettings AND load_config ---
from context_engine.config_loader import KGSettings, load_config # To get connection details AND for the test block
# --- End Import ---

logger = logging.getLogger(__name__)

# --- Helper Functions for Cypher Generation (Optional but helpful) ---

def _format_node_properties(data: Optional[Dict[str, Any]]) -> str:
    """Formats node properties for a Cypher query, handling different types."""
    if not data:
        return ""
    props = []
    for key, value in data.items():
        # Basic type handling - quote strings, keep numbers/booleans as is
        if isinstance(value, str):
            # Escape backslashes and single quotes within the string
            escaped_value = value.replace('\\', '\\\\').replace("'", "\\'")
            props.append(f"`{key}`: '{escaped_value}'")
        elif isinstance(value, (int, float, bool)):
            props.append(f"`{key}`: {str(value).lower() if isinstance(value, bool) else value}")
        elif value is None:
            # Generally, we don't set properties to null explicitly unless needed
            # props.append(f"`{key}`: null")
            pass # Skip null properties
        else:
            # Handle lists or other types if needed, maybe convert to string or JSON string?
            # For simplicity, let's skip complex types for now or convert to string
            logger.warning(f"Skipping complex property type {type(value)} for key '{key}' in Cypher formatting.")
            # props.append(f"`{key}`: '{str(value)}'") # Example: convert to string
    return "{" + ", ".join(props) + "}"

# --- Neo4jKnowledgeGraph Class ---

class Neo4jKnowledgeGraph(BaseKnowledgeGraph):
    """
    Knowledge Graph implementation using Neo4j database.
    Connects using the Bolt driver.
    """

    def __init__(self, settings: KGSettings):
        """
        Initializes the Neo4j driver and checks connectivity.

        Args:
            settings: KGSettings object containing connection details
                      (neo4j_uri, neo4j_user, neo4j_password).
        """
        self.settings = settings
        self._driver: Optional[AsyncDriver] = None

        if not all([settings.neo4j_uri, settings.neo4j_user, settings.neo4j_password]):
            raise ValueError("Neo4j connection details (URI, user, password) are missing in settings.")

        try:
            # Extract password string securely
            password = settings.neo4j_password.get_secret_value() if settings.neo4j_password else None
            if not password:
                 raise ValueError("Neo4j password is required.")

            # Create the async driver instance
            self._driver = AsyncGraphDatabase.driver(
                settings.neo4j_uri,
                auth=(settings.neo4j_user, password)
            )
            logger.info(f"Neo4j driver initialized for URI: {settings.neo4j_uri}")
            # Optional: Add a startup check?
            # asyncio.run(self.verify_connectivity()) # Careful with running async in init

        except Exception as e:
            logger.exception(f"Failed to initialize Neo4j driver: {e}")
            self._driver = None # Ensure driver is None if init fails
            raise ConnectionError(f"Could not initialize Neo4j driver: {e}") from e

    async def verify_connectivity(self):
        """Verifies the connection to the Neo4j database."""
        if not self._driver:
            logger.error("Cannot verify connectivity, Neo4j driver not initialized.")
            return False
        try:
            await self._driver.verify_connectivity()
            logger.info("Successfully verified connectivity to Neo4j.")
            return True
        except (ServiceUnavailable, Neo4jError) as e:
            logger.error(f"Neo4j connectivity verification failed: {e}")
            return False
        except Exception as e:
             logger.exception(f"Unexpected error during Neo4j connectivity check: {e}")
             return False

    async def close(self):
        """Closes the Neo4j driver connection."""
        if self._driver:
            try:
                await self._driver.close()
                logger.info("Neo4j driver closed.")
                self._driver = None
            except Exception as e:
                logger.exception(f"Error closing Neo4j driver: {e}")

    # --- Internal Helper for executing queries ---
    async def _execute_query(self, query: str, parameters: Optional[Dict[str, Any]] = None) -> List[Record]:
        """Executes a Cypher query within a session and returns results."""
        if not self._driver: raise ConnectionError("Neo4j driver is not initialized or closed.")
        parameters = parameters or {}
        results: List[Record] = []
        session: Optional[AsyncSession] = None
        try:
            async with self._driver.session() as session:
                response: Result = await session.run(query, parameters)
                results = [record async for record in response]
                # ---- ADD LOGGING FOR SUMMARY ----
                summary = await response.consume()
                counters = summary.counters
                # Log summary details, especially if writes occurred
                if counters.nodes_created > 0 or counters.nodes_deleted > 0 or \
                   counters.relationships_created > 0 or counters.relationships_deleted > 0 or \
                   counters.properties_set > 0 or counters.labels_added > 0 or counters.labels_removed > 0:
                    logger.debug(
                        f"Query Summary: DB='{summary.database}', "
                        f"NodesCreated={counters.nodes_created}, LabelsAdded={counters.labels_added}, "
                        f"RelsCreated={counters.relationships_created}, PropsSet={counters.properties_set}"
                    )
                else:
                     # Reduce noise for read-only queries if desired
                     # logger.debug("Query Summary: Read-only operation completed.")
                     pass # Or log less detail for reads
                # ---- END LOGGING FOR SUMMARY ----
                return results
        except (Neo4jError, ServiceUnavailable) as e:
            logger.error(f"Neo4j query failed. Query: <{query.strip()}>, Params: {parameters}, Error: {e}") # Log query
            raise
        except Exception as e:
             logger.exception(f"Unexpected error executing Neo4j query. Query: <{query.strip()}>, Params: {parameters}") # Log query
             raise

    # --- Node Operations ---

    async def add_node(self, node_id: NodeID, data: Optional[NodeData] = None, **kwargs) -> None:
        """
        Adds a node with a specific ID and properties.
        Uses MERGE to find/create the node based on node_id.
        Explicitly SETs the label after ensuring the node exists.
        Uses SET n += $other_props for merging properties.
        **Filters properties to ensure Neo4j compatibility.**
        """
        if not self._driver: raise ConnectionError("Neo4j driver not initialized.")
        if not isinstance(node_id, (str, int)): raise TypeError("node_id must be str or int")

        node_data = data or {}
        node_data.update(kwargs)

        label = node_data.get('type', 'GenericNode')
        if not label or not label.isidentifier():
            logger.warning(f"Invalid node type '{label}', using 'GenericNode'.")
            label = 'GenericNode'
        label = label.lower() # Force lowercase label
        node_data['type'] = label # Ensure type property matches label case
        node_data['node_id'] = node_id

        # --- FILTER PROPERTIES FOR NEO4J ---
        props_for_neo4j = {}
        for k, v in node_data.items():
            # Keep node_id separate for MERGE clause
            if k == 'node_id':
                continue
            # Check if value is a primitive type Neo4j accepts
            if isinstance(v, (str, int, float, bool)) or v is None:
                props_for_neo4j[k] = v
            # Check if value is a list of primitives (Neo4j accepts this)
            elif isinstance(v, list) and all(isinstance(item, (str, int, float, bool)) or item is None for item in v):
                 props_for_neo4j[k] = v
            else:
                # Attempt to serialize other types (like dicts) to JSON strings
                # Only do this if it wasn't already handled (like content -> content_json)
                # This adds robustness but check if 'content_json' already exists
                json_key = f"{k}_json"
                if json_key not in node_data: # Avoid double-serializing if already done
                    try:
                        props_for_neo4j[json_key] = json.dumps(v)
                        logger.warning(f"Property '{k}' type {type(v)} not primitive. Storing as JSON string in '{json_key}'.")
                    except TypeError:
                         logger.error(f"Property '{k}' type {type(v)} could not be serialized to JSON. Skipping property.")
                elif k != 'content': # Don't warn if original 'content' is just being skipped
                     logger.debug(f"Skipping property '{k}' (type {type(v)}) as corresponding JSON string '{json_key}' likely exists.")


        # --- END FILTER ---


        # Use MERGE on node_id property only
        # Separate SET for label and properties after MERGE ensures node exists first
        query = f"""
        MERGE (n {{node_id: $node_id}})
        SET n += $props_for_neo4j, n:`{label}`
        """

        params = {
            "node_id": node_id,
            "props_for_neo4j": props_for_neo4j # Pass the filtered properties
        }

        try:
            await self._execute_query(query, params)
            logger.debug(f"Merged node '{node_id}' with label '{label}' and properties: {props_for_neo4j}")
        except Exception:
            logger.error(f"Failed during merge node '{node_id}' Label '{label}'.") # Error already logged by _execute_query
            pass # Re-raise? Or just log failure?

    async def has_node(self, node_id: NodeID) -> bool:
        """Checks if a node with the given node_id property exists."""
        if not self._driver: raise ConnectionError("Neo4j driver not initialized.")
        if not isinstance(node_id, (str, int)): return False # Or raise TypeError

        query = "MATCH (n {node_id: $node_id}) RETURN count(n) > 0 AS exists"
        params = {"node_id": node_id}
        try:
            result = await self._execute_query(query, params)
            return result[0]['exists'] if result else False
        except Exception:
            return False # Assume node doesn't exist if query fails

    async def get_node(self, node_id: NodeID) -> Optional[NodeData]:
        """Retrieves properties for a node with the given node_id property."""
        if not self._driver: raise ConnectionError("Neo4j driver not initialized.")
        if not isinstance(node_id, (str, int)): return None # Or raise TypeError

        # Match any node with the property and return its properties
        query = "MATCH (n {node_id: $node_id}) RETURN properties(n) AS props"
        params = {"node_id": node_id}
        try:
            result = await self._execute_query(query, params)
            if result:
                # Neo4j properties are returned as a dictionary
                return dict(result[0]['props'])
            else:
                return None # Node not found
        except Exception:
             return None # Return None if query fails

    async def update_node(self, node_id: NodeID, data: NodeData, **kwargs) -> None:
        """
        Updates properties for an existing node identified by node_id.
        Overwrites existing properties specified in data/kwargs.
        Does NOT remove properties not mentioned. Use specific REMOVE clause if needed.
        """
        if not self._driver: raise ConnectionError("Neo4j driver not initialized.")
        if not isinstance(node_id, (str, int)): raise TypeError("node_id must be str or int")

        update_data = data.copy()
        update_data.update(kwargs)

        if not update_data:
            logger.debug(f"No update data provided for node '{node_id}'. Skipping update.")
            return

        # Use MATCH and SET. This assumes the node exists.
        # If node might not exist, use MERGE + SET, but MERGE requires label usually.
        # We don't know the label here easily without another query, so MATCH is simpler.
        set_clauses = [f"n.`{k}` = ${k}" for k in update_data.keys()]
        query = f"""
        MATCH (n {{node_id: $node_id}})
        SET {', '.join(set_clauses)}
        """
        # Combine node_id and update data into parameters, ensuring keys are valid
        params = {"node_id": node_id}
        params.update(update_data)

        try:
            await self._execute_query(query, params)
            logger.debug(f"Updated node '{node_id}' with properties: {update_data}")
        except Exception:
            # Error already logged in _execute_query
            logger.warning(f"Failed to update node '{node_id}'. Node might not exist or query failed.")
            pass

    async def remove_node(self, node_id: NodeID) -> None:
        """Removes a node identified by node_id and all its relationships."""
        if not self._driver: raise ConnectionError("Neo4j driver not initialized.")
        if not isinstance(node_id, (str, int)): raise TypeError("node_id must be str or int")

        # Use MATCH and DETACH DELETE to remove node and relationships
        query = "MATCH (n {node_id: $node_id}) DETACH DELETE n"
        params = {"node_id": node_id}
        try:
            await self._execute_query(query, params)
            logger.debug(f"Removed node '{node_id}' and its relationships.")
        except Exception:
            logger.warning(f"Failed to remove node '{node_id}'. Node might not exist or query failed.")
            pass

     # --- Edge Operations ---

    async def add_edge(self, u: NodeID, v: NodeID, data: Optional[EdgeData] = None, **kwargs) -> Optional[EdgeID]:
        """
        Adds a directed relationship between two nodes identified by their 'node_id' property.
        Nodes are matched using their node_id. The relationship type is taken from
        data['relation_type'] or defaults to 'RELATED_TO'.
        Uses MERGE to create the relationship, avoiding duplicates if nodes/type/properties match.
        """
        if not self._driver: raise ConnectionError("Neo4j driver not initialized.")
        if not isinstance(u, (str, int)) or not isinstance(v, (str, int)):
            raise TypeError("u and v node_ids must be str or int")

        edge_data = data or {}
        edge_data.update(kwargs)

        # Determine Relationship Type: Use 'relation_type' or default
        rel_type = edge_data.get('relation_type', 'RELATED_TO')
        if not rel_type or not rel_type.isidentifier():
             logger.warning(f"Invalid relationship type '{rel_type}', using 'RELATED_TO'.")
             rel_type = 'RELATED_TO'
             edge_data['relation_type'] = rel_type # Store used type

        # Prepare properties for Cypher query
        # We often don't put all data as properties on relationships, but let's allow it
        props_cypher = _format_node_properties(edge_data) # Re-use node formatter

        # MATCH nodes by their node_id property
        # MERGE the relationship between them. MERGE prevents duplicate relationships
        # *if the type and ALL properties match exactly*. If properties differ,
        # MERGE will create a new relationship. If only type matters for uniqueness,
        # consider CREATE or a more complex MERGE involving ON CREATE SET / ON MATCH SET.
        # For simplicity now, MERGE with properties ensures we don't add the exact same edge twice.
        query = f"""
        MATCH (a {{node_id: $u_id}}), (b {{node_id: $v_id}})
        MERGE (a)-[r:`{rel_type}` {props_cypher}]->(b)
        RETURN elementId(r) AS internal_id
        """
        # Alternative using parameters for properties (safer):
        # query = f"""
        # MATCH (a {{node_id: $u_id}}), (b {{node_id: $v_id}})
        # MERGE (a)-[r:`{rel_type}`]->(b)
        # SET r = $props
        # RETURN elementId(r) AS internal_id
        # """
        # params = {"u_id": u, "v_id": v, "props": edge_data} # Needs edge_data cleaned

        # Sticking with formatted properties for now, simpler _format function needed
        params = {"u_id": u, "v_id": v}


        try:
            result = await self._execute_query(query, params)
            if result and result[0]['internal_id']:
                logger.debug(f"Merged relationship: ({u})-[:`{rel_type}` {props_cypher}]->({v})")
                # We don't have a simple key, returning None for EdgeID per Base Class for now
                return None
            else:
                # This might happen if one of the nodes doesn't exist
                logger.warning(f"Failed to merge relationship ({u})-[:{rel_type}]->({v}). Nodes might not exist.")
                return None
        except Exception:
            # Error logged in _execute_query
             logger.warning(f"Exception during add_edge ({u})-[:{rel_type}]->({v}).")
             return None

    async def has_edge(self, u: NodeID, v: NodeID, key: Optional[Any] = None) -> bool:
        """
        Checks if a relationship exists between two nodes.
        Matches nodes by node_id.
        If key is provided AND it's a string, it's treated as the relationship type.
        Otherwise, checks for *any* relationship.
        """
        if not self._driver: raise ConnectionError("Neo4j driver not initialized.")
        if not isinstance(u, (str, int)) or not isinstance(v, (str, int)): return False

        rel_match_clause = ""
        # If key is provided and is a string, assume it's the relationship type
        if key and isinstance(key, str) and key.isidentifier():
            # CORRECT SYNTAX: :`REL_TYPE` directly inside the brackets
            rel_match_clause = f":`{key}`"
        elif key:
             logger.warning(f"Ignoring non-string/invalid key '{key}' provided to has_edge. Checking for any relationship.")

        # CORRECTED QUERY: Use r followed by the type clause (or nothing for any type)
        query = f"""
        MATCH (a {{node_id: $u_id}})-[r{rel_match_clause}]->(b {{node_id: $v_id}})
        RETURN count(r) > 0 AS exists
        """
        params = {"u_id": u, "v_id": v}
        try:
            result = await self._execute_query(query, params)
            # Ensure result is not empty before accessing index 0
            return result[0]['exists'] if result else False
        except Exception:
            # Error logged by _execute_query
            return False # Assume edge doesn't exist if query fails

    async def get_edge(self, u: NodeID, v: NodeID, key: Optional[Any] = None) -> Optional[EdgeData]:
        """
        Retrieves properties for a relationship between two nodes.
        Matches nodes by node_id.
        If key is provided AND it's a string, it's treated as the relationship type
        to match. Otherwise, it retrieves the properties of the *first* relationship found.
        """
        if not self._driver: raise ConnectionError("Neo4j driver not initialized.")
        if not isinstance(u, (str, int)) or not isinstance(v, (str, int)): return None

        rel_match_clause = ""
        # If key is provided and is a string, assume it's the relationship type
        if key and isinstance(key, str) and key.isidentifier():
            rel_match_clause = f":`{key}`"
        elif key:
             logger.warning(f"Ignoring non-string/invalid key '{key}' provided to get_edge. Matching first relationship.")

        # Match the relationship and return its properties
        # LIMIT 1 ensures we only get data for one edge if multiple match (e.g., if key is None)
        query = f"""
        MATCH (a {{node_id: $u_id}})-[r{rel_match_clause}]->(b {{node_id: $v_id}})
        RETURN properties(r) AS props
        LIMIT 1
        """
        params = {"u_id": u, "v_id": v}
        try:
            result = await self._execute_query(query, params)
            if result:
                # Neo4j properties are returned as a dictionary
                return dict(result[0]['props'])
            else:
                return None # Edge not found
        except Exception:
             return None # Return None if query fails

    # Remove @abstractmethod / Replace temporary implementation
    async def update_edge(self, u: NodeID, v: NodeID, data: EdgeData, key: Optional[Any] = None, **kwargs) -> None:
        """
        Updates properties for relationships between two nodes.
        Matches nodes by node_id.
        If key is provided AND it's a string, it's treated as the relationship type
        to match. Otherwise, it updates properties of *ALL* relationships between u and v.
        Overwrites existing properties specified in data/kwargs.
        """
        if not self._driver: raise ConnectionError("Neo4j driver not initialized.")
        if not isinstance(u, (str, int)) or not isinstance(v, (str, int)): raise TypeError("u/v node_ids invalid")

        update_data = data.copy()
        update_data.update(kwargs)

        if not update_data:
            logger.debug(f"No update data provided for edge ({u})->({v}). Skipping update.")
            return

        rel_match_clause = ""
        rel_type_log = "any"
        if key and isinstance(key, str) and key.isidentifier():
            rel_match_clause = f":`{key}`"
            rel_type_log = key
        elif key:
            logger.warning(f"Ignoring non-string/invalid key '{key}' for update_edge. Updating ALL edges between nodes.")

        # Use MATCH and SET. This assumes the relationship exists.
        set_clauses = [f"r.`{k}` = ${k}" for k in update_data.keys()]
        query = f"""
        MATCH (a {{node_id: $u_id}})-[r{rel_match_clause}]->(b {{node_id: $v_id}})
        SET {', '.join(set_clauses)}
        """
        params = {"u_id": u, "v_id": v}
        params.update(update_data)

        try:
            await self._execute_query(query, params)
            logger.debug(f"Updated relationship(s) ({u})-[:{rel_type_log}]->({v}) with properties: {update_data}")
        except Exception:
            logger.warning(f"Failed to update edge(s) ({u})-[:{rel_type_log}]->({v}). Relationship might not exist or query failed.")
            pass

    # Remove @abstractmethod / Replace temporary implementation
    async def remove_edge(self, u: NodeID, v: NodeID, key: Optional[Any] = None) -> None:
        """
        Removes relationships between two nodes.
        Matches nodes by node_id.
        If key is provided AND it's a string, it's treated as the relationship type
        to delete. Otherwise, it removes *ALL* relationships between u and v.
        """
        if not self._driver: raise ConnectionError("Neo4j driver not initialized.")
        if not isinstance(u, (str, int)) or not isinstance(v, (str, int)): raise TypeError("u/v node_ids invalid")

        rel_match_clause = ""
        rel_type_log = "any"
        if key and isinstance(key, str) and key.isidentifier():
            rel_match_clause = f":`{key}`"
            rel_type_log = key
        elif key:
             logger.warning(f"Ignoring non-string/invalid key '{key}' for remove_edge. Removing ALL edges between nodes.")

        # Use MATCH and DELETE r
        query = f"""
        MATCH (a {{node_id: $u_id}})-[r{rel_match_clause}]->(b {{node_id: $v_id}})
        DELETE r
        """
        params = {"u_id": u, "v_id": v}
        try:
            await self._execute_query(query, params)
            logger.debug(f"Removed relationship(s) ({u})-[:{rel_type_log}]->({v}).")
        except Exception:
            logger.warning(f"Failed to remove edge(s) ({u})-[:{rel_type_log}]->({v}). Relationship might not exist or query failed.")
            pass

    # --- Query Operations (Implementations) ---

    async def get_neighbors(self, node_id: NodeID) -> List[NodeID]:
        """
        Gets the node_ids of immediate neighbors connected by outgoing relationships,
        EXCLUDING nodes with the label 'Memory' by default.
        """
        if not self._driver: raise ConnectionError("Neo4j driver not initialized.")
        if not isinstance(node_id, (str, int)): return []

        # Match outgoing neighbors, filter out Memory nodes, and return their node_id
        query = """
        MATCH (a {node_id: $node_id})-->(neighbor)
        WHERE NOT 'Memory' IN labels(neighbor)
        RETURN neighbor.node_id AS neighbor_id
        """
        # Alternative: If you want to include Memories sometimes, add a parameter
        # async def get_neighbors(self, node_id: NodeID, include_memories: bool = False) -> List[NodeID]:
        # query = f"""
        # MATCH (a {{node_id: $node_id}})-->(neighbor)
        # {'' if include_memories else "WHERE NOT 'Memory' IN labels(neighbor)"}
        # RETURN neighbor.node_id AS neighbor_id
        # """

        params = {"node_id": node_id}
        try:
            results = await self._execute_query(query, params)
            # Extract the node_id from each record
            return [record['neighbor_id'] for record in results if record['neighbor_id'] is not None]
        except Exception:
            return [] # Return empty list on error

    # Replace temporary implementation
    async def find_nodes(self, conditions: Dict[str, Any]) -> List[NodeID]:
        """
        Finds nodes matching ALL specified property conditions.
        If 'type' is provided in conditions, it's used to match the node label (case-insensitive).
        Other conditions match properties.
        """
        if not self._driver: raise ConnectionError("Neo4j driver not initialized.")
        if not conditions: return []

        where_clauses = []
        params = {}
        i = 0
        label_match = ""
        node_type = conditions.get('type')

        # Handle Label Matching first
        if node_type:
            if isinstance(node_type, str) and node_type.isidentifier():
                # Match label case-insensitively using lower() if needed,
                # but since we store as lowercase, we match lowercase directly.
                label_match = f":`{node_type.lower()}`"
            else:
                 logger.warning(f"Ignoring invalid 'type' condition for label matching: {node_type}")
                 # If type is invalid, should we still try to match the property? Let's skip for now.
                 node_type = None # Prevent matching property if label is invalid

        # Handle Property Matching (excluding 'type' if it was valid for label match)
        for key, value in conditions.items():
            if key == 'type' and node_type: # Skip 'type' if it was used as label
                continue

            param_name = f"prop_val_{i}"
            # Use backticks for property names
            where_clauses.append(f"n.`{key}` = ${param_name}")
            params[param_name] = value
            i += 1

        where_clause_str = " AND ".join(where_clauses)

        # Construct the full query
        query = f"""
        MATCH (n{label_match})
        {f'WHERE {where_clause_str}' if where_clause_str else ''}
        RETURN n.node_id AS node_id
        """
        logger.debug(f"Executing find_nodes query: {query} with params: {params}") # Log query

        try:
            results = await self._execute_query(query, params)
            found_ids = [record['node_id'] for record in results if record['node_id'] is not None]
            logger.debug(f"find_nodes found IDs: {found_ids}")
            return found_ids
        except Exception as e:
             # Error logged in _execute_query
             logger.error(f"find_nodes failed for conditions: {conditions}")
             return []

    # Replace temporary implementation
    async def find_edges(self, conditions: Dict[str, Any]) -> List[EdgeID]:
            """
            Finds relationships matching specific conditions.
            Conditions can include 'u' (source node_id), 'v' (target node_id),
            'relation_type' (relationship type), and key-value pairs for relationship properties.
            Returns a list of tuples: (source_node_id, target_node_id, relation_type, properties_dict).
            """
            if not self._driver: raise ConnectionError("Neo4j driver not initialized.")
            if not conditions: return []

            match_parts = []
            where_clauses = []
            params = {}
            param_idx = 0

            # --- Added Logging for REMEMBERS ---
            is_remembers_query = conditions.get("relation_type") == "REMEMBERS"
            if is_remembers_query:
                logger.debug(f"FIND_EDGES searching for REMEMBERS: Conditions={conditions}")
            # --- End specific log ---

            # Handle node matching
            u_id = conditions.get("u")
            v_id = conditions.get("v")
            a_match = "(a)"
            b_match = "(b)"
            if u_id is not None:
                params[f"u_id_{param_idx}"] = u_id
                a_match = f"(a {{node_id: $u_id_{param_idx}}})"
                param_idx += 1
            if v_id is not None:
                params[f"v_id_{param_idx}"] = v_id
                b_match = f"(b {{node_id: $v_id_{param_idx}}})"
                param_idx += 1

            # Handle relationship type matching
            rel_type = conditions.get("relation_type")
            rel_match = "[r]"
            # Use lowercase for matching relationship types if labels are stored lowercase
            # However, relationship types don't have separate labels like nodes,
            # their type IS their identifier. Stick to original case provided.
            if rel_type and isinstance(rel_type, str) and rel_type.replace('_','').isalnum(): # Basic check for valid type identifier
                rel_match = f"[r:`{rel_type}`]" # Use backticks for safety
            elif rel_type:
                logger.warning(f"Ignoring invalid 'relation_type' condition: {rel_type}")

            # Handle relationship property matching
            prop_conditions = {
                k: v for k, v in conditions.items()
                if k not in ["u", "v", "relation_type"]
            }
            for key, value in prop_conditions.items():
                param_name = f"prop_val_{param_idx}"
                # Use backticks for property names
                where_clauses.append(f"r.`{key}` = ${param_name}")
                params[param_name] = value
                param_idx += 1

            # Construct query
            where_clause_str = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
            query = f"""
            MATCH {a_match}-{rel_match}->{b_match}
            {where_clause_str}
            RETURN a.node_id AS u_id, b.node_id AS v_id, type(r) AS rel_type, properties(r) AS props
            """
            # --- Added Logging for REMEMBERS ---
            if is_remembers_query:
                logger.debug(f"Executing REMEMBERS query: {query} with params: {params}")
            # --- End specific log ---

            try:
                results = await self._execute_query(query, params)
                # Define EdgeID for Neo4j as a tuple for consistency with base class expectations
                # (u_id, v_id, type, props_dict)
                edge_list = [
                    (record['u_id'], record['v_id'], record['rel_type'], dict(record['props']))
                    for record in results
                    if record['u_id'] is not None and record['v_id'] is not None and record['rel_type'] is not None
                ]
                # --- Added Logging for REMEMBERS ---
                if is_remembers_query:
                    logger.debug(f"REMEMBERS query returned {len(edge_list)} edges.")
                # --- End specific log ---
                return edge_list # type: ignore # Ignore type hint mismatch temporarily if EdgeID is stricter
            except Exception as e:
                # Log specific failure for REMEMBERS queries
                if is_remembers_query:
                    logger.error(f"REMEMBERS query failed for conditions: {conditions}", exc_info=True)
                else:
                    # Log generic failure for other find_edges queries
                    logger.error(f"find_edges failed for conditions: {conditions}", exc_info=True)
                return []

    # --- Graph Operations ---

    async def clear(self) -> None:
        """Removes all nodes and relationships from the graph."""
        if not self._driver: raise ConnectionError("Neo4j driver not initialized.")
        logger.warning("Clearing Neo4j graph...")
        query = "MATCH (n) DETACH DELETE n"
        try:
            await self._execute_query(query)
            logger.info("Cleared all nodes and relationships from Neo4j graph.")
        except Exception:
            logger.error("Failed to clear Neo4j graph.")
            pass

# --- Example Usage / Test Block (Add tests for query methods) ---
async def _neo4j_test_main():
    logging.basicConfig(level=logging.DEBUG)
    logger_test = logging.getLogger("Neo4jTest")
    settings = None

    try:
        settings_container = load_config(force_reload=True)
        settings = settings_container.kg
        if settings.type != 'neo4j': raise ValueError("KG_TYPE not 'neo4j'")
        if not settings.neo4j_password: raise ValueError("NEO4J_PASSWORD missing")
    except Exception as e: logger_test.error(f"Failed to load valid Neo4j settings: {e}"); return

    kg: Optional[Neo4jKnowledgeGraph] = None
    try:
        logger_test.info("--- Initializing Neo4jKnowledgeGraph ---")
        kg = Neo4jKnowledgeGraph(settings)
        connected = await kg.verify_connectivity()
        if not connected: raise ConnectionError("Connection failed.")

        logger_test.info("\n--- Clearing Graph ---")
        await kg.clear(); await asyncio.sleep(0.5)

        logger_test.info("\n--- Adding Test Data ---")
        await kg.add_node("player", name="Hero", hp=100, type="Character", state="idle")
        await kg.add_node("goblin", name="Gruk", hp=25, type="Character", state="guarding")
        await kg.add_node("key", name="Rusty Key", type="Item", color="rust")
        await kg.add_node("chest", name="Wooden Chest", type="Item", state="locked")
        await kg.add_node("room1", name="Start Room", type="Location", light="dim")
        await kg.add_node("room2", name="Cave", type="Location", light="dark")

        await kg.add_edge("player", "room1", relation_type="LOCATED_IN")
        await kg.add_edge("goblin", "room1", relation_type="LOCATED_IN")
        await kg.add_edge("key", "room1", relation_type="LOCATED_IN")
        await kg.add_edge("chest", "room1", relation_type="LOCATED_IN")
        await kg.add_edge("room1", "room2", relation_type="CONNECTS_TO", direction="north")
        await kg.add_edge("goblin", "chest", relation_type="GUARDS")
        await kg.add_edge("player", "key", relation_type="HAS_ITEM") # Player starts with key for this test
        logger_test.info("Test data added.")
        await asyncio.sleep(0.5)

        logger_test.info("\n--- Testing Query Operations ---")

        logger_test.info("\nTesting get_neighbors('player')...")
        player_neighbors = await kg.get_neighbors("player")
        logger_test.info(f"Player neighbors: {player_neighbors}") # Should be ['room1', 'key']

        logger_test.info("\nTesting find_nodes({'type': 'Character'})...")
        characters = await kg.find_nodes({'type': 'Character'})
        logger_test.info(f"Characters found: {characters}") # Should be ['player', 'goblin']

        logger_test.info("\nTesting find_nodes({'type': 'Item', 'state': 'locked'})...")
        locked_items = await kg.find_nodes({'type': 'Item', 'state': 'locked'})
        logger_test.info(f"Locked items found: {locked_items}") # Should be ['chest']

        logger_test.info("\nTesting find_edges({'relation_type': 'LOCATED_IN', 'v': 'room1'})...")
        in_room1 = await kg.find_edges({'relation_type': 'LOCATED_IN', 'v': 'room1'})
        logger_test.info(f"Entities in room1: {in_room1}") # Should list edges for player, goblin, key, chest

        logger_test.info("\nTesting find_edges({'u': 'goblin', 'relation_type': 'GUARDS'})...")
        goblin_guards = await kg.find_edges({'u': 'goblin', 'relation_type': 'GUARDS'})
        logger_test.info(f"Goblin guards: {goblin_guards}") # Should list edge to chest

        logger_test.info("\n--- Test Sequence Complete (Check Neo4j Browser!) ---")

    except ConnectionError as e:
         logger_test.error(f"Connection Error during test: {e}")
    except Exception as e:
        logger_test.exception(f"An error occurred during the Neo4j test: {e}")
    finally:
        if kg:
            # Optional: Clear graph again after test?
            # logger_test.info("\n--- Clearing Graph After Test ---")
            # await kg.clear()
            logger_test.info("--- Closing Connection ---")
            await kg.close()

if __name__ == "__main__":
    asyncio.run(_neo4j_test_main())