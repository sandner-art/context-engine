# context_engine/llm/prompt_manager.py

import logging
from pathlib import Path
from typing import Dict, Any
from jinja2 import Environment, FileSystemLoader, select_autoescape, TemplateNotFound

logger = logging.getLogger(__name__)

class PromptManager:
    """Handles loading and rendering of Jinja2 prompt templates."""

    def __init__(self, template_dir: Path):
        if not template_dir.is_dir():
            # Log error but potentially allow fallback later? Or raise?
            logger.error(f"Prompt template directory not found or not a directory: {template_dir}")
            # Raise error to prevent initialization with bad config?
            raise FileNotFoundError(f"Prompt template directory not found: {template_dir}")

        self.template_dir = template_dir
        try:
            self.env = Environment(
                loader=FileSystemLoader(str(template_dir)), # Jinja needs string path
                autoescape=select_autoescape(default=False), # No HTML escaping needed for prompts
                trim_blocks=True, # Helps manage whitespace
                lstrip_blocks=True # Helps manage whitespace
            )
            logger.info(f"PromptManager initialized with template directory: {template_dir}")
        except Exception as e:
            logger.exception(f"Failed to initialize Jinja2 environment for {template_dir}: {e}")
            raise

    def render(self, template_name: str, context: Dict[str, Any]) -> str:
        """
        Renders a prompt template with the given context.

        Args:
            template_name: The filename of the template (e.g., 'agent_reasoning.j2').
            context: A dictionary containing variables for the template.

        Returns:
            The rendered prompt string.

        Raises:
            TemplateNotFound: If the template file doesn't exist.
            Exception: If rendering fails.
        """
        try:
            template = self.env.get_template(template_name)
            rendered_prompt = template.render(context)
            logger.debug(f"Rendered template '{template_name}'")
            # Optionally log the full prompt at DEBUG level if needed, be wary of size/secrets
            # logger.debug(f"Rendered prompt content:\n{rendered_prompt}")
            return rendered_prompt
        except TemplateNotFound:
            logger.error(f"Prompt template '{template_name}' not found in {self.template_dir}")
            raise # Re-raise for calling code to handle
        except Exception as e:
            logger.exception(f"Error rendering prompt template '{template_name}': {e}")
            raise # Re-raise for calling code to handle

# Example Usage (for testing this file directly)
if __name__ == "__main__":
    logging.basicConfig(level=logging.DEBUG)

    # Assume config/prompts exists relative to project root
    # Need to calculate path relative to *this* file location when run directly
    current_dir = Path(__file__).parent
    project_root = current_dir.parent.parent # context-engine/context-engine -> context-engine/
    template_path = project_root / "config/prompts"

    # Create dummy templates for testing
    template_path.mkdir(parents=True, exist_ok=True)
    dummy_template_name = "test_template.j2"
    dummy_template_content = "Hello, {{ name }}! Your goal is {{ goal }}."
    with open(template_path / dummy_template_name, "w") as f:
        f.write(dummy_template_content)

    try:
        prompt_manager = PromptManager(template_path)
        context = {"name": "Agent 007", "goal": "save the world"}
        rendered = prompt_manager.render(dummy_template_name, context)
        print(f"\nRendered Prompt:\n{rendered}\n")

        # Test non-existent template
        try:
            prompt_manager.render("non_existent.j2", {})
        except TemplateNotFound as e:
            print(f"Successfully caught expected error: {e}")

    except Exception as e:
        print(f"An error occurred during PromptManager test: {e}")
    finally:
        # Clean up dummy file
        (template_path / dummy_template_name).unlink(missing_ok=True)