"""
Bridge FastAPI Application

REST API for CAD analysis and Vertex BD intelligence.
"""

import logging
from pathlib import Path
from typing import Optional
import tempfile
import shutil

from fastapi import FastAPI, File, UploadFile, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from .pipeline import BridgeAnalysisPipeline
from .models.cad_models import ProjectAnalysis, WallType, OpeningType
from .vertex.checklist_generator import ChecklistStatus

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="Bridge API",
    description="CAD Analysis & Vertex BD Intelligence System API",
    version="1.0.0",
)

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory project storage (replace with database in production)
_projects: dict[str, BridgeAnalysisPipeline] = {}


# =============================================================================
# Request/Response Models
# =============================================================================

class ProjectCreateRequest(BaseModel):
    """Request to create a new project."""
    project_name: Optional[str] = None


class ProjectResponse(BaseModel):
    """Response with project info."""
    project_id: str
    project_name: str
    status: str
    message: str


class AnalysisSummary(BaseModel):
    """Summary of project analysis."""
    project_id: str
    project_name: str
    external_walls: int
    internal_lb_walls: int
    internal_nlb_walls: int
    doors: int
    windows: int
    trusses: int
    roof_panels: int
    warnings_count: int


class ChecklistItemResponse(BaseModel):
    """Checklist item response."""
    id: str
    step_number: int
    title: str
    description: str
    vertex_path: str
    status: str
    inputs: dict
    notes: list[str]


class GuidanceStepResponse(BaseModel):
    """Guidance step response."""
    step_number: int
    title: str
    reason: str
    vertex_module: str
    vertex_path: str
    settings: dict
    substeps: list[str]
    common_mistakes: list[str]


class ScheduleResponse(BaseModel):
    """Schedule data response."""
    name: str
    columns: list[str]
    data: list[dict]


class ValidationWarningResponse(BaseModel):
    """Validation warning response."""
    id: str
    severity: str
    category: str
    message: str
    element_id: Optional[str]
    suggested_fix: Optional[str]


# =============================================================================
# API Endpoints
# =============================================================================

@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "name": "Bridge API",
        "version": "1.0.0",
        "description": "CAD Analysis & Vertex BD Intelligence System",
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}


@app.post("/api/upload", response_model=ProjectResponse)
async def upload_file(
    file: UploadFile = File(...),
    project_name: Optional[str] = Query(None, description="Optional project name"),
):
    """
    Upload a CAD file for analysis.
    
    Accepts DWG or DXF files. Returns project ID for subsequent queries.
    """
    # Validate file extension
    filename = file.filename or "unknown"
    ext = Path(filename).suffix.lower()
    
    if ext not in [".dwg", ".dxf"]:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {ext}. Only DWG and DXF files are supported."
        )
    
    try:
        # Save uploaded file to temp location
        with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = tmp.name
        
        # Create pipeline and analyze
        pipeline = BridgeAnalysisPipeline()
        project = pipeline.analyze(tmp_path, project_name or filename)
        
        # Store pipeline for later queries
        _projects[project.project_id] = pipeline
        
        # Clean up temp file
        Path(tmp_path).unlink(missing_ok=True)
        
        return ProjectResponse(
            project_id=project.project_id,
            project_name=project.project_name,
            status="completed",
            message=f"Analysis complete. Found {len(project.walls)} walls, "
                    f"{len(project.openings)} openings, {len(project.warnings)} warnings."
        )
        
    except Exception as e:
        logger.error(f"Upload failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/projects")
async def list_projects():
    """List all analyzed projects."""
    projects = []
    for project_id, pipeline in _projects.items():
        if pipeline.project:
            projects.append({
                "project_id": project_id,
                "project_name": pipeline.project.project_name,
                "walls": len(pipeline.project.walls),
                "openings": len(pipeline.project.openings),
            })
    return {"projects": projects}


@app.get("/api/project/{project_id}/analysis", response_model=AnalysisSummary)
async def get_analysis(project_id: str):
    """
    Get analysis results for a project.
    """
    pipeline = _get_pipeline(project_id)
    project = pipeline.project
    
    return AnalysisSummary(
        project_id=project.project_id,
        project_name=project.project_name,
        external_walls=project.summary.external_walls,
        internal_lb_walls=project.summary.internal_lb_walls,
        internal_nlb_walls=project.summary.internal_nlb_walls,
        doors=project.summary.doors,
        windows=project.summary.windows,
        trusses=project.summary.total_trusses,
        roof_panels=project.summary.total_roof_panels,
        warnings_count=len(project.warnings),
    )


@app.get("/api/project/{project_id}/walls")
async def get_walls(
    project_id: str,
    wall_type: Optional[str] = Query(None, description="Filter by wall type"),
):
    """Get all walls for a project."""
    pipeline = _get_pipeline(project_id)
    
    walls = pipeline.project.walls
    
    # Filter by type if specified
    if wall_type:
        try:
            wt = WallType(wall_type)
            walls = [w for w in walls if w.wall_type == wt]
        except ValueError:
            pass
    
    return {
        "count": len(walls),
        "walls": [
            {
                "id": w.id,
                "type": w.wall_type.value,
                "thickness": w.thickness,
                "height": w.height,
                "length": round(w.length, 0),
                "bmt": w.bmt,
                "layer": w.layer,
            }
            for w in walls
        ]
    }


@app.get("/api/project/{project_id}/openings")
async def get_openings(
    project_id: str,
    opening_type: Optional[str] = Query(None, description="Filter by opening type"),
):
    """Get all openings for a project."""
    pipeline = _get_pipeline(project_id)
    
    openings = pipeline.project.openings
    
    # Filter by type if specified
    if opening_type:
        try:
            ot = OpeningType(opening_type)
            openings = [o for o in openings if o.opening_type == ot]
        except ValueError:
            pass
    
    return {
        "count": len(openings),
        "openings": [
            {
                "id": o.id,
                "type": o.opening_type.value,
                "width": o.width,
                "height": o.height,
                "sill_height": o.sill_height,
                "header_height": o.header_height,
                "wall_id": o.parent_wall_id,
            }
            for o in openings
        ]
    }


@app.get("/api/project/{project_id}/checklist")
async def get_checklist(project_id: str):
    """
    Get the auto-generated Vertex BD checklist for a project.
    """
    pipeline = _get_pipeline(project_id)
    
    if not pipeline.checklist:
        raise HTTPException(status_code=404, detail="Checklist not available")
    
    checklist = pipeline.checklist
    
    return {
        "project_id": project_id,
        "progress_percent": checklist.progress_percent,
        "total_items": len(checklist.items),
        "completed_items": len(checklist.get_completed()),
        "items": [
            ChecklistItemResponse(
                id=item.id,
                step_number=item.step_number,
                title=item.title,
                description=item.description,
                vertex_path=item.vertex_path,
                status=item.status.value,
                inputs=item.inputs,
                notes=item.notes,
            ).model_dump()
            for item in checklist.items
        ]
    }


@app.put("/api/project/{project_id}/checklist/{item_id}/complete")
async def complete_checklist_item(project_id: str, item_id: str):
    """Mark a checklist item as completed."""
    pipeline = _get_pipeline(project_id)
    
    if not pipeline.checklist:
        raise HTTPException(status_code=404, detail="Checklist not available")
    
    item = pipeline.checklist.get_by_id(item_id)
    if not item:
        raise HTTPException(status_code=404, detail=f"Item {item_id} not found")
    
    item.status = ChecklistStatus.COMPLETED
    
    return {"message": f"Item {item_id} marked as completed"}


@app.get("/api/project/{project_id}/guidance/{step_number}", response_model=GuidanceStepResponse)
async def get_guidance(project_id: str, step_number: int):
    """
    Get step-by-step Vertex BD guidance for a specific step.
    """
    pipeline = _get_pipeline(project_id)
    
    guidance = pipeline.get_guidance(step_number)
    
    if not guidance:
        raise HTTPException(
            status_code=404,
            detail=f"Guidance not available for step {step_number}"
        )
    
    return GuidanceStepResponse(
        step_number=guidance.step_number,
        title=guidance.title,
        reason=guidance.reason,
        vertex_module=guidance.vertex_module,
        vertex_path=guidance.vertex_path,
        settings=guidance.settings,
        substeps=guidance.substeps,
        common_mistakes=guidance.common_mistakes,
    )


@app.get("/api/project/{project_id}/schedules")
async def get_schedules(project_id: str):
    """
    Get all schedules for a project.
    """
    pipeline = _get_pipeline(project_id)
    
    if not pipeline.schedules:
        raise HTTPException(status_code=404, detail="Schedules not available")
    
    return {
        "project_id": project_id,
        "schedules": {
            name: ScheduleResponse(
                name=schedule.name,
                columns=schedule.columns,
                data=schedule.to_table(),
            ).model_dump()
            for name, schedule in pipeline.schedules.items()
        }
    }


@app.get("/api/project/{project_id}/schedule/{schedule_name}")
async def get_schedule(project_id: str, schedule_name: str):
    """Get a specific schedule by name."""
    pipeline = _get_pipeline(project_id)
    
    if not pipeline.schedules or schedule_name not in pipeline.schedules:
        raise HTTPException(status_code=404, detail=f"Schedule '{schedule_name}' not found")
    
    schedule = pipeline.schedules[schedule_name]
    
    return ScheduleResponse(
        name=schedule.name,
        columns=schedule.columns,
        data=schedule.to_table(),
    )


@app.get("/api/project/{project_id}/warnings")
async def get_warnings(project_id: str):
    """Get all validation warnings for a project."""
    pipeline = _get_pipeline(project_id)
    
    return {
        "project_id": project_id,
        "count": len(pipeline.project.warnings),
        "warnings": [
            ValidationWarningResponse(
                id=w.id,
                severity=w.severity.value,
                category=w.category,
                message=w.message,
                element_id=w.element_id,
                suggested_fix=w.suggested_fix,
            ).model_dump()
            for w in pipeline.project.warnings
        ]
    }


@app.delete("/api/project/{project_id}")
async def delete_project(project_id: str):
    """Delete a project from memory."""
    if project_id not in _projects:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
    
    del _projects[project_id]
    return {"message": f"Project {project_id} deleted"}


# =============================================================================
# Helper Functions
# =============================================================================

def _get_pipeline(project_id: str) -> BridgeAnalysisPipeline:
    """Get pipeline by project ID or raise 404."""
    if project_id not in _projects:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
    
    pipeline = _projects[project_id]
    if not pipeline.project:
        raise HTTPException(status_code=404, detail=f"Project {project_id} has no analysis")
    
    return pipeline


# =============================================================================
# Run with: uvicorn src.main:app --reload
# =============================================================================
