from typing import Generic
from typing import Optional
from typing import TypeVar

from pydantic import BaseModel
from pydantic import Field

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    code: int = 0
    message: str = "ok"
    data: T


class CursorPaginationParams(BaseModel):
    """Cursor-based pagination request parameters."""
    cursor: Optional[str] = None  # opaque cursor from previous page
    limit: int = Field(default=50, ge=1, le=200)


class CursorPaginationMeta(BaseModel):
    """Pagination metadata in list responses."""
    has_more: bool = False
    next_cursor: Optional[str] = None
    total: Optional[int] = None


class PaginatedResponse(BaseModel, Generic[T]):
    """Wrapper for paginated list responses."""
    code: int = 0
    message: str = "ok"
    data: list[T]
    pagination: CursorPaginationMeta

