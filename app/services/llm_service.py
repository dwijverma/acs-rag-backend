import re
from functools import lru_cache

from openai import AsyncOpenAI

from app.core.config import get_settings


class LLMService:
    def __init__(self):
        self.settings = get_settings()
        self.client = None
        if self.settings.groq_api_key:
            self.client = AsyncOpenAI(
                api_key=self.settings.groq_api_key,
                base_url="https://api.groq.com/openai/v1",
                timeout=120.0,
                max_retries=2,
            )

    async def caption_image(self, prompt: str, image_base64: str, mime_type: str) -> str:
        if not self.client:
            return ""
        response = await self.client.chat.completions.create(
            model=self.settings.vision_model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{mime_type};base64,{image_base64}"
                            },
                        },
                    ],
                }
            ],
            temperature=0.1,
        )
        return response.choices[0].message.content or ""

    async def caption_table(self, prompt: str) -> str:
        if not self.client:
            return ""
        response = await self.client.chat.completions.create(
            model=self.settings.chat_model,
            messages=[
                {
                    "role": "system",
                    "content": "You write concise technical captions for SOP tables.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.1,
        )
        return response.choices[0].message.content or ""

    async def answer(self, query: str, context: str) -> str:
        if not self.client:
            return "LLM is not configured. Set GROQ_API_KEY to generate answers."
        response = await self.client.chat.completions.create(
            model=self.settings.chat_model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You answer employee SOP questions using only the provided context. "
                        "If an image is relevant, include its marker exactly as [asset:<asset_id>] "
                        "immediately after the sentence it supports. Do not put all image markers "
                        "at the end. If the answer is not in context, say so."
                    ),
                },
                {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {query}"},
            ],
            temperature=0.1,
        )
        return response.choices[0].message.content or ""


def answer_to_blocks(answer: str, asset_lookup: dict[str, dict]) -> list[dict]:
    blocks: list[dict] = []
    pattern = re.compile(r"\[asset:([A-Za-z0-9_-]+)\]")
    cursor = 0
    for match in pattern.finditer(answer):
        text = answer[cursor : match.start()].strip()
        if text:
            blocks.append({"type": "text", "content": text})
        asset_id = match.group(1)
        asset = asset_lookup.get(asset_id)
        if asset:
            blocks.append(
                {
                    "type": "image",
                    "asset_id": asset_id,
                    "caption": asset.get("caption"),
                    "url": f"/assets/{asset_id}",
                }
            )
        cursor = match.end()
    remaining = answer[cursor:].strip()
    if remaining:
        blocks.append({"type": "text", "content": remaining})
    return blocks or [{"type": "text", "content": answer}]


@lru_cache
def get_llm_service() -> LLMService:
    return LLMService()
