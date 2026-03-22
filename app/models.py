from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import date

class Place(BaseModel):
    external_id: int
    notes: Optional[str] = ""
    is_visited: bool = False

class ProjectBase(BaseModel):
    name: str
    description: Optional[str] = None
    start_date: Optional[date] = None

class ProjectCreate(ProjectBase):
    places: List[Place] = Field(default_factory=list, max_length=10)


class ListOfPlaces(BaseModel):
    places: List[Place] = Field(default_factory=list, max_length=10)

class AddingOfPlaces(BaseModel):
    places: List[Place] = Field(default_factory=list, max_length=10, min_length=1)


class ProjectResponse(ProjectBase):
    id: str
    is_completed: bool = False

class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    start_date: Optional[date] = None