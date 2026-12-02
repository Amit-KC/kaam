from pydantic import BaseModel, Field


class WsTicket(BaseModel):
    ticket: str
    expires_in: int = Field(description="Seconds until the ticket stops being accepted")
