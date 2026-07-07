from pydantic import BaseModel, ConfigDict


class TeamMember(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    user_id: str
    username: str
    is_active: bool


class Team(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    team_name: str
    members: list[TeamMember]


class TeamAddResponse(BaseModel):
    team: Team


class DeactivateTeamRequest(BaseModel):
    team_name: str


class DeactivateTeamResponse(BaseModel):
    team_name: str
    deactivated_count: int
