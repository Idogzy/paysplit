from fastapi import FastAPI
from api.health import router
from api.auth import router as auth_router
from api.users import router as users_router
from api.wallets import router as wallets_router
from api.beneficiaries import router as beneficiaries_router

app = FastAPI(
    title="PaySplit API",
    description="An API for automating salary allocation, savings and beneficiary transfers.",
    version="1.0.0"
)

app.include_router(router)
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(wallets_router)
app.include_router(beneficiaries_router)

