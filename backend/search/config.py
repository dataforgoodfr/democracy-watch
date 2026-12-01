from pydantic import BaseModel


class DuckDbParams(BaseModel):
    path: str
