
"""Response schemas for bank directory results."""

from pydantic import BaseModel


class BankResponse(BaseModel):
    """A single bank's provider identifier, code, and display name."""

    id: int
    code: str
    name: str


class BanksListResponse(BaseModel):
    """The provider status, message, and returned bank list."""

    status: str
    message: str
    data: list[BankResponse]
