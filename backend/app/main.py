from fastapi import FastAPI
from app.api.routers.edges import router as edges_router
from app.core.config import settings
from app.api.routers.health import router as health_router
from app.api.routers.projects import router as projects_router
from app.api.routers.maps import router as maps_router
from app.api.routers.nodes import router as nodes_router
from app.api.routers.areas import router as areas_router
from app.api.routers.graph import router as graph_router
from app.api.routers.routes import router as routes_router
from app.api.routers.recurring_tasks import router as recurring_tasks_router
from app.api.routers.simulations import router as simulations_router
from app.api.routers.diagnostics import router as diagnostics_router
from app.api.routers.robot_profiles import router as robot_profiles_router
from app.api.routers.robot_instances import router as robot_instances_router
from app.api.routers.reports import router as reports_router
from fastapi.middleware.cors import CORSMiddleware
from app.api.routers.comparison_presets import router as comparison_presets_router

app = FastAPI(
    title=settings.APP_NAME,
    debug=settings.DEBUG,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(areas_router)
app.include_router(edges_router)
app.include_router(health_router)
app.include_router(projects_router)
app.include_router(maps_router)
app.include_router(nodes_router)
app.include_router(graph_router)
app.include_router(routes_router)
app.include_router(recurring_tasks_router)
app.include_router(simulations_router)
app.include_router(diagnostics_router)
app.include_router(robot_profiles_router)
app.include_router(robot_instances_router)
app.include_router(reports_router)
app.include_router(comparison_presets_router)

@app.get("/")
def root():
    return {
        "app": settings.APP_NAME,
        "env": settings.APP_ENV,
        "debug": settings.DEBUG,
    }