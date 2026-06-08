from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.generation_history import GenerationHistory


async def create_history_item(
    session: AsyncSession,
    *,
    prompt: str,
    result: str,
    creativity: float,
    max_tokens: int,
    inference_time_seconds: float,
    model_name: str,
) -> GenerationHistory:
    # ORM
    item = GenerationHistory(
        prompt=prompt,
        result=result,
        creativity=creativity,
        max_tokens=max_tokens,
        parameters={"creativity": creativity, "max_tokens": max_tokens},
        inference_time_seconds=inference_time_seconds,
        model_name=model_name,
    )
    session.add(item)
    await session.commit()
    await session.refresh(item)
    return item


async def list_history_items(session: AsyncSession, limit: int = 20) -> list[GenerationHistory]:
    # ORM
    statement = select(GenerationHistory).order_by(GenerationHistory.created_at.desc()).limit(limit)
    result = await session.execute(statement)
    return list(result.scalars().all())
