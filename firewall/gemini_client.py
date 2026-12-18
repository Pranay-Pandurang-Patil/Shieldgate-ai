
import os
import logging

from dotenv import load_dotenv
from google import genai
from google.genai import types
from groq import AsyncGroq

load_dotenv()

logger = logging.getLogger(__name__)

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

_gemini_client = None
_groq_client = None


def get_gemini_client():
    """Create the Gemini client lazily."""
    global _gemini_client

    if _gemini_client is None:
        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is missing.")

        _gemini_client = genai.Client(api_key=api_key)

    return _gemini_client


def get_groq_client():
    """Create the Groq client lazily."""
    global _groq_client

    if _groq_client is None:
        api_key = os.getenv("GROQ_API_KEY")

        if not api_key:
            raise RuntimeError("GROQ_API_KEY is missing.")

        _groq_client = AsyncGroq(api_key=api_key)

    return _groq_client


async def generate_with_gemini(
    messages: list[dict],
    system_instruction: str | None = None,
) -> str:
    """Generate a response using Gemini."""

    client = get_gemini_client()

    contents = [
        types.Content(
            role="model" if message["role"] == "assistant" else "user",
            parts=[types.Part.from_text(text=message["content"])],
        )
        for message in messages
        if message["role"] in ("user", "assistant")
    ]

    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        temperature=0.3,
        max_output_tokens=1024,
    )

    response = await client.aio.models.generate_content(
        model=GEMINI_MODEL,
        contents=contents,
        config=config,
    )

    if not response.text:
        raise RuntimeError("Gemini returned an empty response.")

    return response.text


async def generate_with_groq(
    messages: list[dict],
    system_instruction: str | None = None,
) -> str:
    """Generate a response using Groq as the fallback provider."""

    client = get_groq_client()

    groq_messages = []

    if system_instruction:
        groq_messages.append({
            "role": "system",
            "content": system_instruction,
        })

    groq_messages.extend(
        {
            "role": message["role"],
            "content": message["content"],
        }
        for message in messages
        if message["role"] in ("user", "assistant")
    )

    response = await client.chat.completions.create(
        model=GROQ_MODEL,
        messages=groq_messages,
        temperature=0.3,
        max_tokens=1024,
    )

    content = response.choices[0].message.content

    if not content:
        raise RuntimeError("Groq returned an empty response.")

    return content


async def generate_response(
    messages: list[dict],
    system_instruction: str | None = None,
) -> str:
    """
    Try Gemini first.
    If Gemini fails, automatically use Groq.
    """

    try:
        response = await generate_with_gemini(
            messages=messages,
            system_instruction=system_instruction,
        )

        logger.info("Response generated successfully using Gemini.")
        return response

    except Exception as gemini_error:
        logger.warning(
            "Gemini failed. Switching to Groq fallback. Error: %s",
            gemini_error,
        )

    try:
        response = await generate_with_groq(
            messages=messages,
            system_instruction=system_instruction,
        )

        logger.info("Response generated successfully using Groq fallback.")
        return response

    except Exception as groq_error:
        logger.error("Both Gemini and Groq failed.")

        raise RuntimeError(
            f"AI providers unavailable. Gemini and Groq both failed. "
            f"Groq error: {groq_error}"
        ) from groq_error
