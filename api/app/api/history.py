from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.schemas.generation import HistoryItemResponse
from app.services.history import list_history_items

router = APIRouter(tags=["history"])


@router.get("/history", response_model=list[HistoryItemResponse])
async def get_history(
    limit: int = Query(default=20, ge=1, le=100, description="Количество записей истории."),
    session: AsyncSession = Depends(get_session),
) -> list[HistoryItemResponse]:
    # ORM
    items = await list_history_items(session, limit=limit)
    return [HistoryItemResponse.model_validate(item) for item in items]
