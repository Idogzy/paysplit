
from fastapi import FastAPI

from api.health import router
from api.auth import router as auth_router
from api.users import router as users_router
from api.wallets import router as wallets_router
from api.beneficiaries import router as beneficiaries_router
from api.split_rules import router as split_rules_router
from api.split_executions import router as split_executions_router
from api.banks import router as banks_router
from api.kyc import router as kyc_router
from api.salary_accounts import router as salary_accounts_router
from api.webhooks import router as webhooks_router
from api.transfers import router as transfers_router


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
app.include_router(split_rules_router)
app.include_router(split_executions_router)
app.include_router(banks_router)
app.include_router(kyc_router)
app.include_router(salary_accounts_router)
app.include_router(webhooks_router)
app.include_router(transfers_router)
