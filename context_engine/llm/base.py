# context_engine/llm/base.py

from abc import ABC, abstractmethod
from typing import Any, Optional, Dict, List, AsyncGenerator
from pydantic import BaseModel

# Optional: Define Pydantic models for structured input/output if needed later
class LLMResponse(BaseModel):
    text: str
    model_name: Optional[str] = None
    finish_reason: Optional[str] = None
    usage: Optional[Dict[str, int]] = None # e.g., {'prompt_tokens': 50, 'completion_tokens': 100}

class BaseLLMClient(ABC):
    """Abstract base class for Large Language Model client interactions."""

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        temperature: Optional[float] = None, # Use None to signify backend default
        max_tokens: Optional[int] = None,
        stop_sequences: Optional[List[str]] = None,
        model_name: Optional[str] = None, # Allow overriding default model
        # Add other common parameters like top_p, presence_penalty etc. if needed
        **kwargs # Allow passing backend-specific parameters
    ) -> LLMResponse:
        """
        Generate a text completion based on the provided prompt.

        Args:
            prompt: The input text prompt.
            temperature: Sampling temperature.
            max_tokens: Maximum number of tokens to generate.
            stop_sequences: List of strings to stop generation at.
            model_name: Specific model to use for this request.
            **kwargs: Additional backend-specific arguments.

        Returns:
            An LLMResponse object containing the generated text and metadata.
        """
        pass

    # Optional: Add streaming support later if needed
    # @abstractmethod
    # async def generate_stream(
    #     self,
    #     prompt: str,
    #     # ... other parameters ...
    # ) -> AsyncGenerator[LLMResponse, None]:
    #     """Generate text completion as an asynchronous stream."""
    #     # Yield LLMResponse objects incrementally
    #     yield # Example - Needs proper implementation
    #     pass

    @abstractmethod
    async def close(self) -> None:
        """Perform any cleanup (e.g., close HTTP client sessions)."""
        pass

    async def __aenter__(self):
        # Basic async context manager support
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        # Ensure close is called when exiting context
        await self.close()