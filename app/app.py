import math
from typing import Optional

import httpx
from bson import ObjectId
from fastapi import FastAPI, HTTPException, status
from fastapi.encoders import jsonable_encoder
from pymongo import ReturnDocument

from app.database import projects_collection
from app.models import ProjectResponse, ProjectCreate, ProjectUpdate, Place, ListOfPlaces, AddingOfPlaces

app = FastAPI()

async def verify_place_exists(external_id: int) -> bool:
    url = f"https://api.artic.edu/api/v1/artworks/{external_id}"
    async with httpx.AsyncClient() as client_http:
        try:
            response = await client_http.get(url, timeout=5.0)
            return response.status_code == 200
        except httpx.RequestError:
            return False


@app.get("/projects")
async def list_travel_projects(page: int = 1, limit: int = 10):
    if page < 1: page = 1
    if limit < 1: limit = 10

    skip = (page - 1) * limit

    total_count = await projects_collection.count_documents({})

    # Count max pages
    max_pages = math.ceil(total_count / limit) if total_count > 0 else 1

    projects = []
    cursor = projects_collection.find().skip(skip).limit(limit)

    async for project in cursor:
        project["id"] = str(project.pop("_id"))
        projects.append(project)

    return {
        "total_items": total_count,
        "total_pages": max_pages,
        "current_page": page,
        "per_page": limit,
        "projects": projects
    }


@app.get("/projects/{project_id}")
async def get_single_project(project_id: str):
    # Searching in database by its ID
    project = await projects_collection.find_one({"_id": ObjectId(project_id)})

    if not project:
        raise HTTPException(status_code=404, detail="Travel project not found")

    # Creating ID for client
    project["id"] = str(project.pop("_id"))

    return project


@app.get("/projects/{project_id}/places", response_model=ListOfPlaces)
async def list_project_places(project_id: str):
    # Searching project by ID
    project = await projects_collection.find_one({"_id": ObjectId(project_id)})

    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    return project.get("places", [])


@app.get("/projects/{project_id}/places/{external_id}")
async def get_single_place(project_id: str, external_id: int):
    # Project search
    project = await projects_collection.find_one({"_id": ObjectId(project_id)})

    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Searching for the location in the places array
    place = next((p for p in project.get("places", []) if p["external_id"] == external_id), None)

    if not place:
        raise HTTPException(status_code=404, detail="Place not found in this project")

    return place


@app.post("/projects", response_model=ProjectResponse)
async def create_project(project: ProjectCreate):
    # Validation of each place using API
    for place in project.places:
        if not await verify_place_exists(place.external_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)

    # Checking duplicates inside of request
    ext_ids = [p.external_id for p in project.places]
    if len(ext_ids) != len(set(ext_ids)):
        raise HTTPException(status_code=400, detail="Duplicate places in request")

    # Validation of each place using API
    for place in project.places:
        exists = await verify_place_exists(place.external_id)
        if not exists:
            raise HTTPException(
                status_code=400,
                detail=f"Place with external ID {place.external_id} does not exist in Art Institute API"
            )

    project_data = jsonable_encoder(project)
    project_data["is_completed"] = False


    result = await projects_collection.insert_one(project_data)
    return {**project_data, "id": str(result.inserted_id)}


@app.delete("/projects/{project_id}")
async def delete_project(project_id: str):
    # Finding project by its ID
    project = await projects_collection.find_one({"_id": ObjectId(project_id)})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Check if there places that have already been visited
    places = project.get("places", [])
    has_visited_places = any(place.get("is_visited") is True for place in places)

    if has_visited_places:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete project because some places have already been visited."
        )
    # Deleting
    await projects_collection.delete_one({"_id": ObjectId(project_id)})

    return {"message": "Project successfully removed"}


@app.patch("/projects/{project_id}")
async def update_project(project_id: str, update_data: ProjectUpdate):
    # Transferring model into dict, passing None fields
    data_to_update = update_data.model_dump(exclude_unset=True)

    if not data_to_update:
        raise HTTPException(status_code=400, detail="No data provided to update")
    # Data processing for MongoDB
    full_update = jsonable_encoder(data_to_update)

    result = await projects_collection.update_one(
        {"_id": ObjectId(project_id)},
        {"$set": full_update}
    )

    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Project not found")

    return {"message": "Project information updated successfully"}


@app.post("/projects/{project_id}/places")
async def add_place_to_project(project_id: str, new_place: AddingOfPlaces):
    # Searching project in DB
    project = await projects_collection.find_one({"_id": ObjectId(project_id)})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Limits check
    if len(project.get("places", [])) + len(new_place.places) > 10:
        raise HTTPException(status_code=400, detail="Cannot be more than 10 places")

    # Validation
    for place in new_place.places:
        # Duplicates check
        if any(p["external_id"] == place.external_id for p in project.get("places", [])):
            raise HTTPException(status_code=400, detail="This place is already added to the project")
        # Validation from API
        is_valid = await verify_place_exists(place.external_id)
        if not is_valid:
            raise HTTPException(status_code=400, detail="Invalid external ID: Place not found in Art Institute API")

    place_data = jsonable_encoder(new_place.places)

    await projects_collection.update_one(
        {"_id": ObjectId(project_id)},
        {"$push": {"places": {"$each": place_data}}}
    )

    return {"message": "Place added successfully", "place": place_data}


@app.patch("/projects/{project_id}/places/{external_id}")
async def update_place_in_project(
        project_id: str, external_id: int, notes: Optional[str] = None, is_visited: Optional[bool] = None
):
    # Using "places.$" to get access for element in array
    update_fields = {}
    if notes is not None:
        update_fields["places.$.notes"] = notes
    if is_visited is not None:
        update_fields["places.$.is_visited"] = is_visited

    if not update_fields:
        raise HTTPException(status_code=400, detail="No data provided to update")

    # Updating place
    project = await projects_collection.find_one_and_update(
        {"_id": ObjectId(project_id), "places.external_id": external_id},
        {"$set": update_fields},
        return_document=ReturnDocument.AFTER
    )

    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Check if place have been visited
    all_visited = all(p.get("is_visited", False) for p in project.get("places", []))

    if all_visited:
        await projects_collection.update_one(
            {"_id": ObjectId(project_id)},
            {"$set": {"is_completed": True}}
        )

    return {"message": "Place updated successfully", "is_project_completed": all_visited}


