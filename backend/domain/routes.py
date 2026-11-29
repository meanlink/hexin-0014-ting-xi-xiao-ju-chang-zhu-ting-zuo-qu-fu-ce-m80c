from fastapi import APIRouter

from domain import layout_api, profile_api, reading_api, release_api, retest_api

router = APIRouter()
for module in (layout_api, reading_api, profile_api, release_api, retest_api):
    router.include_router(module.router)
