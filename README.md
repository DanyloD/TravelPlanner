# Travel Management API

A robust asynchronous RESTful API built for a Travel Company. This system allows users to plan trips, manage places to visit (integrated with the Art Institute of Chicago API), and track project completion.

## 🛠 Tech Stack
* **Language:** Python 3.11+
* **Framework:** FastAPI
* **Package Manager:** [uv](https://github.com/astral-sh/uv) (for lightning-fast dependency management)
* **Database:** MongoDB 6.0.5
* **Infrastucture:** Docker & Docker Compose
* **Validation:** Pydantic v2

## 🚀 Getting Started

### 1. Prerequisites
* [Docker](https://www.docker.com/get-started) and Docker Compose installed.
* [uv](https://docs.astral.sh/uv/) (optional, if running locally without Docker).

### 2. Running with Docker (Recommended)
The easiest way to start the project is using Docker Compose. This will set up both the FastAPI backend and the MongoDB database automatically.

```bash
docker compose up --build
```
## Admin
```bash
http://0.0.0.0:8000/docs
```