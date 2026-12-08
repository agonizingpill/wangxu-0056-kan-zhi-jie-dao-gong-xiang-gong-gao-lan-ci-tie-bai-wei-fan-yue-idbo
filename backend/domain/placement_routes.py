"""Plan, estimate, mount and recover an authorized public bulletin tile."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import mounting, placement_jobs, placement_plans, return_counter
from domain.contracts import PlacementInput, PlanInput, ReturnInput

router = APIRouter(tags=["版位预测、领贴及回收"])


@router.post("/placement-plans", status_code=201)
def make_plan(body: PlanInput, actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return placement_plans.start(conn, body, actor["username"])


@router.get("/placement-plans/{code}")
def read(code: str, _actor=Depends(allow())):
    with transaction() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        return {"plan": placement_plans.get(conn, code), "mounted": mounting.for_plan(conn, code),
                "returned": return_counter.for_plan(conn, code)}


@router.post("/placement-plans/{code}/count-forecast", status_code=202)
def forecast(code: str, _actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return placement_jobs.submit(conn, code)


@router.post("/placement-plans/{code}/mounting", status_code=201)
def mount(code: str, body: PlacementInput, actor=Depends(allow("admin"))):
    with transaction() as conn:
        return mounting.approve(conn, code, body, actor["username"])


@router.post("/placement-plans/{code}/returns", status_code=201)
def retrieve(code: str, body: ReturnInput, actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return return_counter.receive(conn, code, body, actor["username"])
