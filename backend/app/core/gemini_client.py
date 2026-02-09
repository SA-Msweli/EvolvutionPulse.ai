import os
import google.generativeai as genai
import logging
import asyncio
import time
from collections import defaultdict
from app.core.config import settings

logger = logging.getLogger(__name__)


class RateLimiter:
    """
    Rate limiter for Gemini API requests.
    
    Respects per-model RPM (Requests Per Minute) limits:
    - Gemini 3 Pro: 15 RPM
    - Gemini 3 Flash: 5 RPM
    - Gemini 2.5 Flash: 5 RPM
    - Gemini 2.5 Flash Lite: 10 RPM
    
    Tracks requests per model and enforces minimum delay between requests.
    """
    
    # RPM limits per model (from Google's free tier)
    RPM_LIMITS = {
        "gemini-3-pro-preview": 15,
        "gemini-3-flash-preview": 5,
        "gemini-2.5-flash": 5,
        "gemini-2.5-flash-lite": 10,
    }
    
    def __init__(self):
        # Track request timestamps per model
        self.request_times: dict[str, list[float]] = defaultdict(list)
        self.lock = asyncio.Lock()
    
    async def wait_if_needed(self, model_name: str):
        """
        Wait if necessary to respect RPM limits for the model.
        
        Args:
            model_name: The model to check rate limit for
        """
        async with self.lock:
            rpm_limit = self.RPM_LIMITS.get(model_name, 15)
            now = time.time()
            
            # Remove timestamps older than 60 seconds
            cutoff = now - 60
            self.request_times[model_name] = [
                t for t in self.request_times[model_name] if t > cutoff
            ]
            
            # If we've hit the limit, wait
            if len(self.request_times[model_name]) >= rpm_limit:
                # Wait until the oldest request is > 60 seconds old
                oldest = self.request_times[model_name][0]
                wait_time = (oldest + 60 - now) + 0.1  # Add 100ms buffer
                
                if wait_time > 0:
                    logger.info(
                        f"Rate limit approaching for {model_name} "
                        f"({len(self.request_times[model_name])}/{rpm_limit} RPM). "
                        f"Waiting {wait_time:.2f}s..."
                    )
                    await asyncio.sleep(wait_time)
                    now = time.time()
            
            # Record this request
            self.request_times[model_name].append(now)


# Global rate limiter instance
_rate_limiter = RateLimiter()


class GeminiClient:
    # Model fallback chain loaded from settings
    # Can be overridden via GEMINI_FALLBACK_MODELS env var
    FALLBACK_MODELS = [m.strip() for m in settings.gemini_fallback_models.split(",")]
    
    # Stage-specific API keys mapping
    STAGE_API_KEYS = {
        "goals": "GEMINI_API_KEY_GOALS",
        "plans": "GEMINI_API_KEY_PLANS",
        "tasks": "GEMINI_API_KEY_TASKS",
        "progress": "GEMINI_API_KEY_PROGRESS",
        "coach": "GEMINI_API_KEY_COACH",
    }

    def __init__(self, api_key: str | None = None, model_name: str | None = None, stage: str | None = None):
        """
        Initialize Gemini client with optional stage-specific API key.
        
        Args:
            api_key: Explicit API key (overrides stage-specific keys)
            model_name: Specific model to use (defaults to first in fallback chain)
            stage: Stage name ('goals', 'plans', 'tasks', 'progress', 'coach')
                   If provided, uses stage-specific API key
        """
        # Determine which API key to use
        if api_key:
            self.api_key = api_key
            self.stage = None
        elif stage and stage in self.STAGE_API_KEYS:
            env_var = self.STAGE_API_KEYS[stage]
            self.api_key = os.getenv(env_var)
            self.stage = stage
            if not self.api_key:
                logger.warning(f"Stage-specific API key {env_var} not found, falling back to default")
                self.api_key = os.getenv("GEMINI_API_KEY")
        else:
            self.api_key = os.getenv("GEMINI_API_KEY")
            self.stage = None
        
        if not self.api_key:
            raise ValueError(
                "No API key provided. Set GEMINI_API_KEY or stage-specific key and pass api_key/stage parameter."
            )
        
        genai.configure(api_key=self.api_key)
        
        # Use provided model or default to primary
        self.model_name = model_name or self.FALLBACK_MODELS[0]
        self.model = genai.GenerativeModel(self.model_name)

    async def generate(self, prompt: str) -> dict:
        """Generate text using Gemini API"""
        response = self.model.generate_content(prompt)
        return {"text": response.text}

    async def stream(self, prompt: str):
        """Stream text generation from Gemini API"""
        response = self.model.generate_content(prompt, stream=True)
        for chunk in response:
            yield {"text": chunk.text}

    def tool_call(self, tool_name: str, args: dict) -> dict:
        """Call a tool through Gemini API"""
        prompt = f"Call tool {tool_name} with args: {args}"
        response = self.model.generate_content(prompt)
        return {"tool": tool_name, "args": args, "result": response.text}

    @classmethod
    async def generate_with_fallback(cls, prompt: str, api_key: str | None = None, stage: str | None = None) -> dict:
        """
        Generate content with automatic model fallback on quota exceeded.
        
        Uses stage-specific API key if provided, ensuring quota isolation between stages.
        Tries models in order from GEMINI_FALLBACK_MODELS configuration.
        
        Implements rate limiting to respect RPM (Requests Per Minute) limits:
        - Gemini 3 Pro: 15 RPM
        - Gemini 3 Flash: 5 RPM
        - Gemini 2.5 Flash: 5 RPM
        - Gemini 2.5 Flash Lite: 10 RPM
        
        Also implements exponential backoff between fallback attempts (100ms, 200ms, 400ms).
        
        Args:
            prompt: The prompt to generate content for
            api_key: Optional explicit API key (overrides stage-specific key)
            stage: Stage name ('goals', 'plans', 'tasks', 'progress', 'coach')
                   If provided, uses stage-specific API key for quota isolation
            
        Returns:
            dict with keys:
                - text: Generated content
                - model_used: Which model was used
                - fallback: Whether a fallback model was used
                - stage: Which stage was used (if provided)
                
        Raises:
            RuntimeError: If all models are exhausted or unavailable
        """
        import google.api_core.exceptions
        
        # Determine API key to use
        if api_key:
            use_api_key = api_key
            use_stage = None
        elif stage and stage in cls.STAGE_API_KEYS:
            env_var = cls.STAGE_API_KEYS[stage]
            use_api_key = os.getenv(env_var)
            use_stage = stage
            if not use_api_key:
                logger.warning(f"Stage-specific API key {env_var} not found for stage '{stage}', falling back to default")
                use_api_key = os.getenv("GEMINI_API_KEY")
        else:
            use_api_key = os.getenv("GEMINI_API_KEY")
            use_stage = None
        
        if not use_api_key:
            raise ValueError(
                "No API key provided. Set GEMINI_API_KEY or stage-specific key and pass api_key/stage parameter."
            )
        
        stage_info = f" (stage: {use_stage})" if use_stage else ""
        
        # Exponential backoff delays (in seconds) between fallback attempts
        # Used when a model fails, to give rate limiter time to recover
        backoff_delays = [0.1, 0.2, 0.4]  # 100ms, 200ms, 400ms
        
        for attempt_idx, model_name in enumerate(cls.FALLBACK_MODELS):
            # Add delay before attempting fallback models (not before first attempt)
            if attempt_idx > 0 and attempt_idx - 1 < len(backoff_delays):
                delay = backoff_delays[attempt_idx - 1]
                logger.info(f"Waiting {delay}s before trying fallback model {model_name}{stage_info}...")
                await asyncio.sleep(delay)
            
            try:
                # Check rate limit and wait if necessary
                await _rate_limiter.wait_if_needed(model_name)
                
                client = cls(api_key=use_api_key, model_name=model_name, stage=use_stage)
                response = await client.generate(prompt)
                
                is_fallback = model_name != cls.FALLBACK_MODELS[0]
                if is_fallback:
                    logger.info(f"Generated content using fallback model: {model_name}{stage_info}")
                else:
                    logger.info(f"Generated content using primary model: {model_name}{stage_info}")
                
                return {
                    "text": response["text"],
                    "model_used": model_name,
                    "fallback": is_fallback,
                    "stage": use_stage
                }
                
            except google.api_core.exceptions.ResourceExhausted as e:
                # Rate limit (429) or quota exhausted
                error_msg = str(e)
                if "quota" in error_msg.lower():
                    logger.warning(f"Quota exceeded for {model_name}{stage_info}, trying next model...")
                else:
                    logger.warning(f"Rate limited for {model_name}{stage_info}, trying next model with backoff...")
                continue
                
            except google.api_core.exceptions.NotFound as e:
                logger.warning(f"Model {model_name} not found{stage_info}: {e}, trying next model...")
                continue
                
            except Exception as e:
                logger.error(f"Error with {model_name}{stage_info}: {e}, trying next model...")
                continue
        
        # All models exhausted
        logger.error(f"All fallback models exhausted or unavailable{stage_info}")
        raise RuntimeError(
            f"All Gemini models are currently unavailable{stage_info}. "
            "Please check your API quota at https://aistudio.google.com/app/apikey"
        )

    @classmethod
    def get_api_key_for_stage(cls, stage: str) -> str:
        """
        Get the appropriate API key for a specific stage.
        
        Args:
            stage: One of 'goals', 'plans', 'tasks', 'progress', 'coach'
            
        Returns:
            API key for the stage, or default GEMINI_API_KEY if stage-specific not set
        """
        stage_keys = {
            "goals": "GEMINI_API_KEY_GOALS",
            "plans": "GEMINI_API_KEY_PLANS",
            "tasks": "GEMINI_API_KEY_TASKS",
            "progress": "GEMINI_API_KEY_PROGRESS",
            "coach": "GEMINI_API_KEY_COACH",
        }
        
        env_var = stage_keys.get(stage)
        if env_var:
            api_key = os.getenv(env_var)
            if api_key:
                logger.info(f"Using stage-specific API key for: {stage}")
                return api_key
        
        # Fall back to default key
        default_key = os.getenv("GEMINI_API_KEY")
        if default_key:
            logger.info(f"Using default API key for: {stage}")
            return default_key
        
        raise ValueError(
            f"No API key found for stage '{stage}'. "
            f"Set {env_var} or GEMINI_API_KEY environment variable."
        )
