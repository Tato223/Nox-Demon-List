from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.concurrency import asynccontextmanager
from backend.services import db_service
from backend.routers import levels, auth, users


@asynccontextmanager
async def lifespan(app: FastAPI):
    db_service.create_db_and_tables()
    yield


app = FastAPI(root_path="/api/v1", lifespan=lifespan)

origins = ["*"]  # All origins for now

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {"Status": "Nox List API is currently active!"}


app.include_router(auth.router, prefix="/auth")
app.include_router(levels.router, prefix="/levels")
app.include_router(users.router, prefix="/users")
