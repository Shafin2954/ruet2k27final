"""Every model call goes through `ask`: typed answers, a backup, and the cost on record."""

import asyncio
import base64
import io
import time
from dataclasses import dataclass
from functools import lru_cache

import pypdfium2
from openai import AsyncOpenAI, OpenAIError
from pydantic import BaseModel

from app.config import get_settings
from app.store.database import transaction
from app.store.models import LlmCall

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
MAX_PAGES = 4


@dataclass(frozen=True)
class Model:
    provider: str
    name: str
    input_price: float  # USD for a million tokens
    output_price: float
    effort: str | None = None


# Prices: developers.openai.com/api/docs/pricing and aistudio.google.com/docs/pricing, 1 Jan 2027.
MAIN = Model("openai", "gpt-5.6-luna", 0.20, 1.20, "low")
SECOND = Model("openai", "gpt-5.4-mini", 0.75, 4.50, "low")
BACKUP = Model("gemini", "gemini-3.5-flash-lite", 0.30, 2.50)
CHAIN = (MAIN, SECOND, BACKUP)


@dataclass(frozen=True)
class Purpose:
    """What a call is for, so that its cost lands on the right case."""

    name: str
    run_pk: int | None = None
    case_pk: int | None = None
    message_id: str | None = None


class NoAnswer(Exception):
    """No model gave a usable answer. The caller must choose a safe way on."""


async def ask[Answer: BaseModel](
    purpose: Purpose,
    answer_type: type[Answer],
    instructions: str,
    question: str,
    pdfs: list[bytes] | None = None,
    timeout: float = 20,
    models: tuple[Model, ...] = CHAIN,
) -> Answer:
    """Ask the cheapest model first, and the next one if it fails or is too slow."""
    content = [{"type": "text", "text": question}]
    for pdf in pdfs or []:
        content += await asyncio.to_thread(_pages_as_images, pdf)
    messages = [
        {"role": "system", "content": instructions},
        {"role": "user", "content": content},
    ]
    problems = []
    for model in models:
        if not _key(model.provider):
            continue
        started = time.monotonic()
        try:
            completion = await asyncio.wait_for(
                _client(model.provider).chat.completions.parse(
                    model=model.name,
                    messages=messages,
                    response_format=answer_type,
                    **({"reasoning_effort": model.effort} if model.effort else {}),
                ),
                timeout,
            )
            answer = completion.choices[0].message.parsed
        except (OpenAIError, TimeoutError, ValueError) as error:
            problems.append(f"{model.name}: {type(error).__name__}")
            await _record(purpose, model, None, time.monotonic() - started)
            continue
        await _record(purpose, model, completion.usage, time.monotonic() - started, ok=bool(answer))
        if answer is not None:
            return answer
        problems.append(f"{model.name}: empty answer")
    raise NoAnswer("; ".join(problems) or "no model has a key")


async def _record(purpose: Purpose, model: Model, usage, seconds: float, ok: bool = False) -> None:
    tokens_in = usage.prompt_tokens if usage else 0
    tokens_out = usage.completion_tokens if usage else 0
    cost = (tokens_in * model.input_price + tokens_out * model.output_price) / 1_000_000
    async with transaction() as session:
        session.add(
            LlmCall(
                run_pk=purpose.run_pk,
                case_pk=purpose.case_pk,
                message_id=purpose.message_id,
                purpose=purpose.name,
                model=model.name,
                input_tokens=tokens_in,
                output_tokens=tokens_out,
                cost_usd=cost,
                seconds=round(seconds, 2),
                ok=ok,
            )
        )


def _key(provider: str) -> str:
    settings = get_settings()
    return settings.openai_api_key if provider == "openai" else settings.gemini_api_key


@lru_cache
def _client(provider: str) -> AsyncOpenAI:
    url = GEMINI_URL if provider == "gemini" else None
    return AsyncOpenAI(api_key=_key(provider), base_url=url, max_retries=1)


def _pages_as_images(pdf: bytes) -> list[dict]:
    """Scans have no text to copy, so the model looks at pictures of the pages."""
    images = []
    document = pypdfium2.PdfDocument(pdf)
    for number in range(min(len(document), MAX_PAGES)):
        picture = io.BytesIO()
        document[number].render(scale=1.5).to_pil().convert("L").save(picture, "PNG")
        data = base64.b64encode(picture.getvalue()).decode()
        url = f"data:image/png;base64,{data}"
        images.append({"type": "image_url", "image_url": {"url": url}})
    return images
