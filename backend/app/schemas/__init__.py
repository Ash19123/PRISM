from pydantic import BaseModel, Field


class StartRunRequest(BaseModel):
    repository: str = Field(default="pallets/click", description="Must be a permitted repository slug.")


class RunStarted(BaseModel):
    run_id: str
    repository: str
    base_commit: str
