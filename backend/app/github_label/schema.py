from pydantic import BaseModel, ConfigDict, Field


class CreateGithubLabelRequest(BaseModel):
    name: str
    tenant_id: int
    description: str | None = None  # TODO: добавить во фронтенд


class CreateGithubLabelResponse(BaseModel):
    id: int


class GithubLabelOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class GithubLabelListOut(BaseModel):
    items: list[GithubLabelOut] = Field(default_factory=list)
