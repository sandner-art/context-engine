# context_engine/config_loader.py (or context_engine/config.py)

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, DirectoryPath, FilePath, SecretStr
from typing import Optional, Literal
import logging
from pathlib import Path

# Define project root if needed (adjust if structure differs)
PROJECT_ROOT = Path(__file__).parent.parent # Assumes config is in context_engine/

class LLMSettings(BaseSettings):
    """Configuration specific to LLM interactions."""
    # Example: Load from env var OPENAI_API_KEY or key in .env file
    openai_api_key: Optional[SecretStr] = Field(None, validation_alias='OPENAI_API_KEY')
    # Example: Load from env var ANTHROPIC_API_KEY or key in .env file
    anthropic_api_key: Optional[SecretStr] = Field(None, validation_alias='ANTHROPIC_API_KEY')
    # Example: Default model to use if not specified elsewhere
    default_model_name: str = "gpt-3.5-turbo" # Or a local model identifier
    default_temperature: float = 0.7
    # Add paths for local models if needed
    local_model_path: Optional[DirectoryPath] = None

    # Allow loading from .env file
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT.parent / '.env', extra='ignore')


class KGSettings(BaseSettings):
    """Configuration specific to Knowledge Graph backend."""
    # Example: Choose backend type via env var KG_TYPE or .env key
    type: Literal["memory", "neo4j"] = Field("memory", validation_alias='KG_TYPE')
    # Example: Neo4j specific settings (load from env vars or .env)
    neo4j_uri: Optional[str] = Field(None, validation_alias='NEO4J_URI')
    neo4j_user: Optional[str] = Field("neo4j", validation_alias='NEO4J_USER')
    neo4j_password: Optional[SecretStr] = Field(None, validation_alias='NEO4J_PASSWORD')

    # Allow loading from .env file
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT.parent / '.env', extra='ignore')


class EngineSettings(BaseSettings):
    """Main engine configuration."""
    log_level: str = Field("INFO", validation_alias='LOG_LEVEL')
    # Example: Path to default prompt templates
    prompt_template_dir: DirectoryPath = PROJECT_ROOT / "../config/prompts" # Adjust path relative to this file
    # Example: Path to scenario definitions
    scenario_dir: DirectoryPath = PROJECT_ROOT / "../examples" # Adjust path relative to this file

    llm: LLMSettings = LLMSettings() # Nested settings model for LLM
    kg: KGSettings = KGSettings()   # Nested settings model for KG

    # Load global settings first, then potentially nested ones
    # Allow loading from .env file located in the project root
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT.parent / '.env', # Path to .env file relative to config.py location
        env_nested_delimiter='__',    # Use __ for nested env vars like ENGINE__LLM__DEFAULT_MODEL_NAME
        extra='ignore'               # Ignore extra fields not defined in the model
    )

# --- Function to load configuration ---
_cached_settings: Optional[EngineSettings] = None

def load_config() -> EngineSettings:
    """Loads the engine configuration using Pydantic Settings."""
    global _cached_settings
    if _cached_settings is None:
        try:
            _cached_settings = EngineSettings()
            # You could potentially merge with a YAML file here too if needed
            # e.g., load default_engine.yaml and update _cached_settings
            logging.info("Configuration loaded successfully.")
        except Exception as e:
            logging.exception(f"Error loading configuration: {e}")
            raise # Re-raise exception after logging
    return _cached_settings

# --- Example Usage (Optional - Can be tested elsewhere) ---
if __name__ == "__main__":
    # Example of loading and accessing config
    # Configure logging minimally for this example run
    logging.basicConfig(level=logging.INFO)

    # Create a dummy .env file for testing if it doesn't exist
    env_path = PROJECT_ROOT.parent / '.env'
    if not env_path.exists():
         print("Creating dummy .env file for testing...")
         with open(env_path, "w") as f:
             f.write("OPENAI_API_KEY=sk-dummykeyfromdotenv\n")
             f.write("KG_TYPE=memory\n")
             f.write("ENGINE__LLM__DEFAULT_MODEL_NAME=gpt-4-dummy\n") # Example nested

    settings = load_config()
    print("--- Loaded Configuration ---")
    print(f"Log Level: {settings.log_level}")
    print(f"Prompt Dir: {settings.prompt_template_dir}")
    print(f"Scenario Dir: {settings.scenario_dir}")
    print("\n--- LLM Settings ---")
    print(f"Default Model: {settings.llm.default_model_name}")
    # Use .get_secret_value() for SecretStr types
    print(f"OpenAI Key: {settings.llm.openai_api_key.get_secret_value() if settings.llm.openai_api_key else 'Not Set'}")
    print("\n--- KG Settings ---")
    print(f"KG Type: {settings.kg.type}")
    print(f"Neo4j URI: {settings.kg.neo4j_uri or 'Not Set'}")
    print("--------------------------")