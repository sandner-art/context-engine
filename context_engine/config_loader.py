# context_engine/config_loader.py

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, DirectoryPath, FilePath, SecretStr, validator # Added validator for potential use
from typing import Optional, Literal
import logging
import logging.config # Import needed for dictConfig
import yaml # Import needed to load logging config from YAML
from pathlib import Path

# Define project root correctly relative to this file's location
# If this file is context_engine/config_loader.py, then .parent.parent is the repo root
PROJECT_ROOT = Path(__file__).resolve().parent.parent

class LLMSettings(BaseSettings):
    """Configuration specific to LLM interactions."""
    openai_api_key: Optional[SecretStr] = Field(None, validation_alias='OPENAI_API_KEY')
    anthropic_api_key: Optional[SecretStr] = Field(None, validation_alias='ANTHROPIC_API_KEY')
    default_model_name: str = "gpt-3.5-turbo"
    default_temperature: float = 0.7
    local_model_path: Optional[DirectoryPath] = None
    # Allow loading from .env file located in the project root
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / '.env', extra='ignore')

class KGSettings(BaseSettings):
    """Configuration specific to Knowledge Graph backend."""
    type: Literal["memory", "neo4j"] = Field("memory", validation_alias='KG_TYPE')
    neo4j_uri: Optional[str] = Field(None, validation_alias='NEO4J_URI')
    neo4j_user: Optional[str] = Field("neo4j", validation_alias='NEO4J_USER')
    neo4j_password: Optional[SecretStr] = Field(None, validation_alias='NEO4J_PASSWORD')
    # Allow loading from .env file located in the project root
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / '.env', extra='ignore')

class EngineSettings(BaseSettings):
    """Main engine configuration."""
    log_level: str = Field("INFO", validation_alias='LOG_LEVEL')
    logging_config_path: FilePath = PROJECT_ROOT / "config/logging.yaml"
    prompt_template_dir: DirectoryPath = PROJECT_ROOT / "config/prompts"
    scenario_dir: DirectoryPath = PROJECT_ROOT / "examples"

    llm: LLMSettings = LLMSettings()
    kg: KGSettings = KGSettings()

    # --- Optional: Validator to clean log_level ---
    # Although pydantic-settings usually handles this, you can add explicit cleaning
    # @validator('log_level', pre=True) # Use pre=True to clean before standard validation
    # def clean_log_level_string(cls, v):
    #     if isinstance(v, str):
    #         # Strip whitespace, take only part before #, strip again, uppercase
    #         cleaned = v.strip().split('#')[0].strip().upper()
    #         # Optional: Check if it's a valid level name
    #         # if cleaned not in logging._nameToLevel:
    #         #     raise ValueError(f"Invalid log level: {cleaned}")
    #         return cleaned
    #     return v # Return original if not a string

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / '.env', # Path to .env file in project root
        env_nested_delimiter='__',
        extra='ignore'
    )

# --- Logging Setup Function ---
_logging_configured = False

def setup_logging(config: EngineSettings):
    """Configures logging based on the loaded settings."""
    global _logging_configured
    if _logging_configured:
        # Use logging instead of print once configured (or potentially before if needed)
        logging.debug("Logging already configured.")
        return

    # Use basic config temporarily for setup issues if needed
    initial_log_level = config.log_level.strip().upper() # Get intended level early

    try:
        if config.logging_config_path.is_file():
            print(f"DEBUG: Found logging config file: {config.logging_config_path}") # Debug print
            with open(config.logging_config_path, 'rt') as f:
                log_config_dict = yaml.safe_load(f.read())

            # --- THIS IS THE CRITICAL PART ---
            effective_log_level = initial_log_level # Use the cleaned value
            # --- Add Debug Print ---
            # Print BEFORE attempting to use the value in dictConfig
            print(f"DEBUG: Attempting to set root logger level to: '{effective_log_level}' (type: {type(effective_log_level)})")
            # --- End Debug Print ---

            if 'root' in log_config_dict and 'level' in log_config_dict['root']:
                 # Ensure it's a valid level name before assignment (optional but safe)
                 if effective_log_level not in logging._nameToLevel:
                     raise ValueError(f"Invalid log level name provided: '{effective_log_level}'")
                 log_config_dict['root']['level'] = effective_log_level # Use cleaned value
            else:
                 print("DEBUG: 'root' or 'level' key not found in root logger config in YAML. Cannot override.")


            logging.config.dictConfig(log_config_dict)
            # Use logging now that it *should* be configured
            logging.info(f"Logging configured from file: {config.logging_config_path} with effective root level: {effective_log_level}")
        else:
            # Fallback basic configuration if YAML not found
            print(f"DEBUG: Logging configuration file not found at {config.logging_config_path}.") # Debug print
            logging.basicConfig(level=initial_log_level, # Use cleaned level
                                format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
            logging.warning(f"Using basicConfig with level {initial_log_level}.")

        _logging_configured = True
    except Exception as e:
        # Fallback if YAML loading/parsing fails or level is invalid
        logging.basicConfig(level=logging.INFO) # Use a safe default like INFO
        # Log the exception that occurred during setup
        logging.exception(f"ERROR configuring logging from {config.logging_config_path}. Falling back to basicConfig(level=INFO). Error details:")
        _logging_configured = True # Mark as configured to avoid loops

# --- Function to load configuration (Calls setup_logging) ---
_cached_settings: Optional[EngineSettings] = None

def load_config() -> EngineSettings:
    """Loads the engine configuration and sets up logging."""
    global _cached_settings
    if _cached_settings is None:
        try:
            # Load settings first
            settings = EngineSettings()

            # Set up logging using the loaded settings
            # Make sure setup_logging is robust enough not to crash here
            setup_logging(settings)

            _cached_settings = settings
            # Log this message AFTER setup_logging is called
            logging.info("Configuration loaded successfully.")
        except Exception as e:
             # Use basic config if settings load fails before proper logging setup
             # setup_logging should handle its own errors and fallback now
            if not _logging_configured:
                 logging.basicConfig(level=logging.WARNING) # Minimal fallback
            logging.exception(f"CRITICAL Error loading configuration object: {e}")
            raise # Re-raise the exception causing loading failure
    return _cached_settings

# --- Example Usage (Now uses configured logging) ---
if __name__ == "__main__":
    # No need for basicConfig here anymore, load_config handles it

    # Create a dummy .env file for testing if it doesn't exist
    # This part might not be needed if your actual .env file exists
    env_path = PROJECT_ROOT / '.env'
    if not env_path.exists():
         print("Creating dummy .env file for testing...")
         with open(env_path, "w") as f:
             f.write("# Dummy .env for testing config_loader.py\n")
             f.write("OPENAI_API_KEY=sk-dummykeyfromdotenv\n")
             f.write("KG_TYPE=memory\n")
             f.write("# LOG_LEVEL=DEBUG # Example override\n")
             f.write("ENGINE__LLM__DEFAULT_MODEL_NAME=gpt-4-dummy\n")

    try:
        # This call now loads settings AND configures logging
        settings = load_config()

        # Example log messages at different levels
        # These will now use the handler/formatter/level set up by setup_logging
        logging.debug("This is a debug message (from main block).")
        logging.info("This is an info message (from main block).")
        logging.warning("This is a warning message (from main block).")
        logging.error("This is an error message (from main block).")

        print("\n--- Loaded Configuration (from main block) ---")
        print(f"Log Level: {settings.log_level}") # Display the raw value from settings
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
        # Error should have been logged by load_config
        print(f"\n--- Main execution failed due to configuration or logging setup error ---")
        # Optionally print exception e again if needed for clarity in __main__
        # print(f"Exception details: {e}")