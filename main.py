from fastapi import FastAPI
from api.health import router

app = FastAPI(
    title="PaySplit API",
    description="An API for automating salary allocation, savings and beneficiary transfers.",
    version="1.0.0"
)

app.include_router(router)

