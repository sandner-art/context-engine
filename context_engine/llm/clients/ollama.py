# context_engine/llm/clients/ollama.py

import logging
import httpx # Requires httpx to be installed
from typing import Any, Optional, Dict, List
from ..base import BaseLLMClient, LLMResponse
from context_engine.config_loader import EngineSettings # To get default model etc.

logger = logging.getLogger(__name__)

# Default Ollama API endpoint
DEFAULT_OLLAMA_URL = "http://localhost:11434"

class OllamaClient(BaseLLMClient):
    """LLM Client for interacting with an Ollama API endpoint."""

    def __init__(self, settings: EngineSettings, base_url: Optional[str] = None):
        self.base_url = base_url or DEFAULT_OLLAMA_URL
        # Use settings to get default model or specific config if needed later
        self.default_model = settings.llm.default_model_name
        # Create a persistent async client session
        # Add timeout configuration
        timeout = httpx.Timeout(10.0, connect=5.0, read=60.0) # Example timeouts
        self._client = httpx.AsyncClient(base_url=self.base_url, timeout=timeout)
        logger.info(f"OllamaClient initialized for base URL: {self.base_url}")

    async def generate(
        self,
        prompt: str,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None, # Note: Ollama uses 'num_predict'
        stop_sequences: Optional[List[str]] = None,
        model_name: Optional[str] = None,
        **kwargs # Allow passing other Ollama options
    ) -> LLMResponse:
        """Generate text using the Ollama /api/generate endpoint."""
        target_model = model_name or self.default_model
        api_url = "/api/generate"

        options = {
            "temperature": temperature,
            # Ollama uses num_predict for max tokens, map if needed
            "num_predict": max_tokens if max_tokens is not None else -1, # -1 might mean default/unlimited
            "stop": stop_sequences,
            **kwargs # Pass through other options like top_p, top_k etc.
        }
        # Remove None values as Ollama might not like them
        options = {k: v for k, v in options.items() if v is not None}

        payload = {
            "model": target_model,
            "prompt": prompt,
            "stream": False, # We want the full response here
            "options": options,
        }

        logger.debug(f"Sending request to Ollama {api_url} with model {target_model}")
        try:
            response = await self._client.post(api_url, json=payload)
            response.raise_for_status() # Raise exception for 4xx/5xx errors

            data = response.json()

            # Basic usage stats might be available
            usage = None
            if "eval_count" in data and "prompt_eval_count" in data:
                 usage = {
                     "prompt_tokens": data.get("prompt_eval_count", 0),
                     # eval_count seems to be completion tokens for non-streaming
                     "completion_tokens": data.get("eval_count", 0) - data.get("prompt_eval_count", 0),
                     "total_tokens": data.get("eval_count", 0)
                 }


            # Construct standard response
            return LLMResponse(
                text=data.get("response", "").strip(),
                model_name=data.get("model", target_model),
                finish_reason="stop", # Ollama non-stream doesn't give detailed reasons easily
                usage=usage
            )

        except httpx.RequestError as e:
            logger.error(f"Ollama request failed: {e.__class__.__name__} - {e}")
            # Return an empty response or raise a specific exception
            return LLMResponse(text="", finish_reason="error", model_name=target_model)
        except httpx.HTTPStatusError as e:
             logger.error(f"Ollama returned error status {e.response.status_code}: {e.response.text}")
             # Return an empty response or raise
             return LLMResponse(text="", finish_reason="error", model_name=target_model)
        except Exception as e:
            logger.exception(f"An unexpected error occurred during Ollama generate: {e}")
            # Return an empty response or raise
            return LLMResponse(text="", finish_reason="error", model_name=target_model)


    async def close(self) -> None:
        """Close the httpx client session."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            logger.info("OllamaClient HTTP session closed.")

# Example Usage (for testing this file directly)
async def main():
    # Assumes Ollama is running locally with a model like 'mistral' pulled
    logging.basicConfig(level=logging.DEBUG)

    # Need dummy settings - Import EngineSettings and LLMSettings here for the test block
    from context_engine.config_loader import EngineSettings, LLMSettings

    # Create dummy settings specifying a model Ollama likely has
    # Make sure 'mistral' (or your chosen model) is pulled in Ollama: `ollama pull mistral`
    settings = EngineSettings(llm=LLMSettings(default_model_name="tinyllama"))    

    # Use try-except-finally with async context manager
    try:
        async with OllamaClient(settings) as client:
            prompt = "Why is the sky blue?"
            print(f"Sending prompt to Ollama (Model: {client.default_model}):\n'{prompt}'")

            response = await client.generate(
                prompt,
                temperature=0.5,
                max_tokens=100 # Ollama: num_predict
            )

            print("\n--- Ollama Response ---")
            print(f"Text: {response.text}")
            print(f"Model: {response.model_name}")
            print(f"Finish Reason: {response.finish_reason}")
            print(f"Usage: {response.usage}")
            print("-----------------------")

    except httpx.RequestError as e:
         print(f"\n--- Connection Error ---")
         print(f"Could not connect to Ollama at {DEFAULT_OLLAMA_URL}. Is Ollama running?")
         print(f"Error details: {e}")
    except Exception as e:
         print(f"\n--- An error occurred ---")
         print(f"Error details: {e}")


if __name__ == "__main__":
    # Check if ollama has 'mistral' model, otherwise pull it:
    # ollama pull mistral
    import asyncio
    asyncio.run(main())