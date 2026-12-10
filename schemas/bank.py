
from pydantic import BaseModel


class BankResponse(BaseModel):
    id: int
    code: str
    name: str


class BanksListResponse(BaseModel):
    status: str
    message: str
    data: list[BankResponse]
