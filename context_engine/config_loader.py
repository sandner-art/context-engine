# context_engine/config_loader.py

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, DirectoryPath, FilePath, SecretStr # Removed validator import as it wasn't used
from typing import Optional, Literal
import logging
import logging.config
import yaml
from pathlib import Path

# Define project root correctly relative to this file's location
PROJECT_ROOT = Path(__file__).resolve().parent.parent

class LLMSettings(BaseSettings):
    """Configuration specific to LLM interactions."""
    openai_api_key: Optional[SecretStr] = Field(None, validation_alias='OPENAI_API_KEY')
    anthropic_api_key: Optional[SecretStr] = Field(None, validation_alias='ANTHROPIC_API_KEY')
    default_model_name: str = "mistral" # Default value set here
    default_temperature: float = 0.7
    local_model_path: Optional[DirectoryPath] = None
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / '.env', extra='ignore')

class KGSettings(BaseSettings):
    """Configuration specific to Knowledge Graph backend."""
    type: Literal["memory", "neo4j"] = Field("memory", validation_alias='KG_TYPE')
    neo4j_uri: Optional[str] = Field(None, validation_alias='NEO4J_URI')
    neo4j_user: Optional[str] = Field("neo4j", validation_alias='NEO4J_USER')
    neo4j_password: Optional[SecretStr] = Field(None, validation_alias='NEO4J_PASSWORD')
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / '.env', extra='ignore')

class EngineSettings(BaseSettings):
    """Main engine configuration."""
    log_level: str = Field("INFO", validation_alias='LOG_LEVEL')
    logging_config_path: FilePath = PROJECT_ROOT / "config/logging.yaml"
    prompt_template_dir: DirectoryPath = PROJECT_ROOT / "config/prompts"
    scenario_dir: DirectoryPath = PROJECT_ROOT / "examples"

    llm: LLMSettings = LLMSettings()
    kg: KGSettings = KGSettings()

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
        logging.debug("Logging already configured.")
        return

    initial_log_level = config.log_level.strip().upper() # Get intended level early
    logger_setup = logging.getLogger('config_loader.setup') # Dedicated logger for setup

    try:
        if config.logging_config_path.is_file():
            logger_setup.debug(f"Found logging config file: {config.logging_config_path}")
            with open(config.logging_config_path, 'rt') as f:
                log_config_dict = yaml.safe_load(f.read())

            effective_log_level = initial_log_level
            logger_setup.debug(f"Attempting to set root logger level to: '{effective_log_level}'")

            if 'root' in log_config_dict and 'level' in log_config_dict['root']:
                 if effective_log_level not in logging._nameToLevel:
                     # Log error but try to proceed with default from YAML
                     logger_setup.error(f"Invalid log level name '{effective_log_level}' provided via env/config. Using level from logging.yaml.")
                     # Keep the level defined in the YAML file instead of raising Error
                     # log_config_dict['root']['level'] = effective_log_level # Don't override
                 else:
                     log_config_dict['root']['level'] = effective_log_level # Override with valid level
                     logger_setup.debug(f"Overriding root logger level in YAML config with '{effective_log_level}'.")
            else:
                 logger_setup.warning("'root' or 'level' key not found in root logger config in YAML. Cannot override level.")

            logging.config.dictConfig(log_config_dict)
            # Use standard logging now
            final_root_level = logging.getLogger().getEffectiveLevel()
            logging.info(f"Logging configured from file: {config.logging_config_path}. Effective root level: {logging.getLevelName(final_root_level)}")
        else:
            # Fallback basic configuration if YAML not found
            logger_setup.warning(f"Logging configuration file not found at {config.logging_config_path}.")
            logging.basicConfig(level=initial_log_level,
                                format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
            logging.warning(f"Using basicConfig with level {initial_log_level}.")

        _logging_configured = True
    except Exception as e:
        # Fallback if YAML loading/parsing fails
        logging.basicConfig(level=logging.INFO) # Use a safe default like INFO
        # Log the exception that occurred during setup
        logging.exception(f"ERROR configuring logging from {config.logging_config_path}. Falling back to basicConfig(level=INFO). Error details:")
        _logging_configured = True # Mark as configured to avoid loops

# --- Function to load configuration (Calls setup_logging) ---
_cached_settings: Optional[EngineSettings] = None

def load_config(force_reload: bool = False) -> EngineSettings: # Added force_reload parameter
    """
    Loads the engine configuration and sets up logging.

    Args:
        force_reload: If True, bypasses the cache and reloads settings
                      from defaults, .env, and environment variables.

    Returns:
        The loaded EngineSettings object.
    """
    global _cached_settings
    # Use cache only if force_reload is False and cache exists
    if not force_reload and _cached_settings is not None:
        # Ensure logging is set up even when returning cached settings
        if not _logging_configured:
             setup_logging(_cached_settings)
        return _cached_settings

    # --- Reloading logic ---
    logger_load = logging.getLogger('config_loader.load') # Dedicated logger
    if force_reload:
         logger_load.debug("Forcing configuration reload (bypassing cache).")
    try:
        # Load settings (this reads defaults, .env, env vars according to pydantic-settings)
        settings = EngineSettings()

        # Set up logging using the newly loaded settings
        # Pass the new settings object, don't rely on cache here
        setup_logging(settings) # setup_logging prevents duplicate setup internally

        _cached_settings = settings # Update cache
       
        logging.info(f"Configuration loaded{' or reloaded' if force_reload else ''}. KG Type: {settings.kg.type}, LLM Default: {settings.llm.default_model_name}")
        return settings

    except Exception as e:
         # Use basic config if settings load fails before proper logging setup
         if not _logging_configured:
             logging.basicConfig(level=logging.WARNING) # Minimal fallback
         logging.exception(f"CRITICAL Error loading configuration object: {e}")
         raise # Re-raise the exception causing loading failure

# --- Example Usage ---
if __name__ == "__main__":
    # Run 1: Load normally (uses cache if available after first run)
    print("\n--- First Load ---")
    try:
        settings1 = load_config()
        logging.info(f"First load successful. Log Level: {settings1.log_level}, LLM Model: {settings1.llm.default_model_name}")
        logging.debug("Debug message after first load.")
    except Exception as e:
        print(f"First load failed: {e}")

    # Run 2: Force reload (bypasses cache, re-reads .env)
    print("\n--- Second Load (Forced Reload) ---")
    # Ensure .env exists for test
    env_path = PROJECT_ROOT / '.env'
    if not env_path.exists(): print("Warning: .env file missing for reload test.")
    try:
        settings2 = load_config(force_reload=True)
        logging.info(f"Forced reload successful. Log Level: {settings2.log_level}, LLM Model: {settings2.llm.default_model_name}")
        logging.debug("Debug message after forced reload.")
    except Exception as e:
        print(f"Forced reload failed: {e}")

    # Run 3: Load again (should use cache populated by run 2)
    print("\n--- Third Load (Should use cache) ---")
    try:
        settings3 = load_config()
        logging.info(f"Third load successful. Log Level: {settings3.log_level}, LLM Model: {settings3.llm.default_model_name}")
    except Exception as e:
        print(f"Third load failed: {e}")

    # Verify cache behavior (optional)
    if 'settings1' in locals() and 'settings3' in locals():
         print(f"\nSettings object identity check (1 vs 3): {settings1 is settings3}") # Should be True if caching worked