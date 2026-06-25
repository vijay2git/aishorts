import asyncio
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from app.routes import export as export_router
from app.routes import projects as projects_router
from app.engine.export_queue import export_queue
from app.config.settings import settings

app = FastAPI(title="AI Shorts Editor", version="0.1.0")

# Include routers
app.include_router(export_router.router, prefix="")
app.include_router(projects_router.router, prefix="")

# Mount static files for exported videos
exports_dir = settings.EXPORTS_DIR
exports_dir.mkdir(parents=True, exist_ok=True)
app.mount("/exports", StaticFiles(directory=str(exports_dir)), name="exports")

@app.on_event("startup")
async def startup_event():
    # Start the export queue worker
    export_queue.start()
    # Optionally start other background tasks

@app.on_event("shutdown")
async def shutdown_event():
    # Cancel the worker task
    export_queue.shutdown()

@app.get("/")
async def root():
    return {"message": "AI Shorts Editor API is running"}

