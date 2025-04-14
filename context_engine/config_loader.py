# context_engine/config_loader.py

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, DirectoryPath, FilePath, SecretStr
from typing import Optional, Literal
import logging
from pathlib import Path

# Define project root correctly relative to this file's location
# If this file is context_engine/config_loader.py, then .parent.parent is the repo root
PROJECT_ROOT = Path(__file__).resolve().parent.parent

class LLMSettings(BaseSettings):
    # ... (LLMSettings definition remains the same) ...
    openai_api_key: Optional[SecretStr] = Field(None, validation_alias='OPENAI_API_KEY')
    anthropic_api_key: Optional[SecretStr] = Field(None, validation_alias='ANTHROPIC_API_KEY')
    default_model_name: str = "gpt-3.5-turbo"
    default_temperature: float = 0.7
    local_model_path: Optional[DirectoryPath] = None
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / '.env', extra='ignore') # Use PROJECT_ROOT here too

class KGSettings(BaseSettings):
    # ... (KGSettings definition remains the same) ...
    type: Literal["memory", "neo4j"] = Field("memory", validation_alias='KG_TYPE')
    neo4j_uri: Optional[str] = Field(None, validation_alias='NEO4J_URI')
    neo4j_user: Optional[str] = Field("neo4j", validation_alias='NEO4J_USER')
    neo4j_password: Optional[SecretStr] = Field(None, validation_alias='NEO4J_PASSWORD')
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / '.env', extra='ignore') # Use PROJECT_ROOT here too

class EngineSettings(BaseSettings):
    """Main engine configuration."""
    log_level: str = Field("INFO", validation_alias='LOG_LEVEL')

    # --- CORRECTED PATHS ---
    # Calculate path directly from PROJECT_ROOT (repo root)
    prompt_template_dir: DirectoryPath = PROJECT_ROOT / "config/prompts"
    scenario_dir: DirectoryPath = PROJECT_ROOT / "examples"
    # --- END CORRECTION ---

    llm: LLMSettings = LLMSettings()
    kg: KGSettings = KGSettings()

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / '.env', # Path to .env file in project root
        env_nested_delimiter='__',
        extra='ignore'
    )

# --- Function to load configuration (remains the same) ---
_cached_settings: Optional[EngineSettings] = None

def load_config() -> EngineSettings:
    """Loads the engine configuration using Pydantic Settings."""
    global _cached_settings
    if _cached_settings is None:
        try:
            # Ensure the directories actually exist *before* validation
            # (Pydantic checks existence, doesn't create)
            prompt_dir_to_check = PROJECT_ROOT / "config/prompts"
            scenario_dir_to_check = PROJECT_ROOT / "examples"
            if not prompt_dir_to_check.is_dir():
                 logging.warning(f"Prompt directory not found, expected at: {prompt_dir_to_check}")
                 # Depending on requirements, you might raise an error here instead
            if not scenario_dir_to_check.is_dir():
                 logging.warning(f"Scenario directory not found, expected at: {scenario_dir_to_check}")
                 # Depending on requirements, you might raise an error here instead

            _cached_settings = EngineSettings()
            logging.info("Configuration loaded successfully.")
        except Exception as e:
            logging.exception(f"Error loading configuration: {e}")
            raise
    return _cached_settings

# --- Example Usage (remains the same, but uses corrected PROJECT_ROOT) ---
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    env_path = PROJECT_ROOT / '.env' # Uses corrected PROJECT_ROOT
    if not env_path.exists():
         print("Creating dummy .env file for testing...")
         with open(env_path, "w") as f:
             f.write("OPENAI_API_KEY=sk-dummykeyfromdotenv\n")
             f.write("KG_TYPE=memory\n")
             f.write("ENGINE__LLM__DEFAULT_MODEL_NAME=gpt-4-dummy\n")

    try:
        settings = load_config()
        print("--- Loaded Configuration ---")
        print(f"Log Level: {settings.log_level}")
        print(f"Prompt Dir: {settings.prompt_template_dir}")
        print(f"Scenario Dir: {settings.scenario_dir}")
        print("\n--- LLM Settings ---")
        print(f"Default Model: {settings.llm.default_model_name}")
        print(f"OpenAI Key: {settings.llm.openai_api_key.get_secret_value() if settings.llm.openai_api_key else 'Not Set'}")
        print("\n--- KG Settings ---")
        print(f"KG Type: {settings.kg.type}")
        print(f"Neo4j URI: {settings.kg.neo4j_uri or 'Not Set'}")
        print("--------------------------")
    except Exception as e:
        print(f"\n--- Failed to load configuration ---") # Catch potential error from load_config
        # Error is already logged by load_config, just indicate failure here