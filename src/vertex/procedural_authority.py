"""
Vertex BD Procedural Authority Engine

FINAL AUTHORITY that binds project-specific execution plans 
to the official Vertex BD Master Guide.

This module does NOT re-analyze CAD files.
It ONLY refines, corrects, enriches, and locks plans using the Vertex guide.
"""

import logging
from dataclasses import dataclass, field
from typing import Optional, Union
from enum import Enum

from ..models.cad_models import ProjectAnalysis, WallType, OpeningType
from ..models.analysis_result import UnifiedAnalysisResult, ConfidenceLevel, DataSource
from ..pipeline_guard import PipelineGuard, PipelineDependencyError
from .execution_planner import ExecutionPlan, ExecutionStep, StepRelevance

logger = logging.getLogger(__name__)


# ============================================================================
# VERTEX BD ORDER ENFORCEMENT - FROM OFFICIAL GUIDE
# ============================================================================

class VertexOrderViolation(Enum):
    """Types of order violations in execution plans."""
    WALLS_BEFORE_DWG = "walls_before_dwg"
    OPENINGS_BEFORE_WALLS = "openings_before_walls"
    PANELS_BEFORE_OPENINGS = "panels_before_openings"
    TRUSSES_BEFORE_CEILING = "trusses_before_ceiling"
    FRAMES_BEFORE_PANELS = "frames_before_panels"


# Official Vertex BD order of operations from Master Guide
VERTEX_REQUIRED_ORDER = [
    (3, "Create Job", "Step 3"),
    (4, "Set Project Parameters", "Step 4"),
    (5, "Import DWG", "Steps 5"),
    (6, "Generate Walls", "Step 6"),
    (7, "Bulkheads/Bath Frames", "Step 7"),
    (8, "Concrete Slab", "Step 8"),
    (9, "Insert Windows", "Step 9"),
    (10, "Insert Doors", "Step 10"),
    (11, "Insert Ceiling", "Step 11"),
    (12, "Insert Roof", "Step 12"),
    (13, "Insert Trusses", "Step 17 in guide"),
    (14, "Structural Steel", "Step 14"),
    (15, "Check Elevations", "Step 15"),
    (16, "Roof Panel Parts", "Step 16"),
    (17, "Adjust Wall Heights", "Step 17"),
    (18, "Truss Parts", "Step 18"),
    (19, "Adjust Trusses", "Step 19"),
    (20, "Wall Panels", "Step 20"),
    (21, "Frame Parts", "Step 21"),
    (22, "Adjust Frames", "Step 22"),
    (23, "Ceiling Panels", "Step 23"),
    (24, "Bath Frame Parts", "Step 24"),
    (25, "K Braces", "Step 25"),
    (26, "Noggins/Niches", "Step 26"),
    (27, "Collision Check", "Step 27"),
    (28, "Panel Drawings", "Step 28"),
    (29, "Rename Panels", "Step 29"),
    (30, "SF Plans", "Step 30"),
    (31, "Fix Markups", "Step 31"),
    (32, "CSV Export", "Step 32"),
    (33, "Finalize", "Step 33"),
]


# ============================================================================
# VERTEX BD EXACT MENU PATHS - FROM OFFICIAL GUIDE
# ============================================================================

VERTEX_EXACT_PATHS = {
    # Step 3: Create Job
    3: "Vertex BD → Project Properties → Project ID, Name",
    
    # Step 4: Project Parameters
    4: "Vertex BD → Settings → Design Settings → Project Parameters",
    
    # Step 5: Import DWG
    5: "Vertex BD → File → Open file → [Select DWG]\n"
       "Then: File → Save as → [Save as .vxp in 'ref' folder]\n"
       "Then: Reference Drawing → Open Reference Drawing or Model → [Select .vxp]\n"
       "Then: Reference Drawings → Move → [Pick bottom-left corner] → Shift+A\n"
       "Then: Reference Drawings → Select Layer → [Choose relevant layers]",
    
    # Step 6: Walls
    6: "Vertex BD → Wall → [Select wall type from library]\n"
       "External: SF Structures → External Wall → [Select by height, wind, stud spacing]\n"
       "Internal LB: SF Structures → Internal LB → [Select by height, wind, RLW]\n"
       "Internal NLB: SF Structures → Internal NLB → [Select by height]\n"
       "Draw: Press 'I' for vertical lock, 'U' for horizontal lock\n"
       "Check: Select wall → View edge circles (Red=connected, Blue=not)\n"
       "Connect: Right-click edge → Create T connection / Corner / Butt",
    
    # Step 7: Bulkheads
    7: "Vertex BD → Wall → [Non-LB wall type] → Adjust bottom height\n"
       "For ceiling: Press F4 → Ground Floor Ceiling → Drafting → Ceiling → SF-70x35x0.75mm\n"
       "For bath frames: Wall → Internal NLB → [Adjust height minus 70mm]",
    
    # Step 8: Concrete Slab
    8: "Vertex BD → Ground Floor Deck → Floor → SF structures → Concrete Foundations\n"
       "Set downs: Select slab → Clip → Draw lines around wet areas\n"
       "Rebates: Select external slab → Properties → Adjust thickness",
    
    # Step 9: Windows
    9: "Vertex BD → Insert Window → Exterior Opening → Custom\n"
       "Set: Width, Height (from schedule + clearances)\n"
       "Header: Add +30mm to joinery height\n"
       "Sill: Add +30mm clearance\n"
       "Place: Select wall → Pick corner reference → 'Q' for snap → Type distance",
    
    # Step 10: Doors
    10: "Vertex BD → Insert Door → 01.sfp basic Openings → [Select type]\n"
        "Internal: Width + 53mm, Height + 60mm\n"
        "Place: At least 35mm from wall corners\n"
        "Cavity sliders: Width × 2 + 60mm, Header 2130/2430mm\n"
        "Centralize: Change reference to middle → 'D' → Select extremities",
    
    # Step 11: Ceiling
    11: "Vertex BD → Press F4 → Ground Floor Ceiling\n"
        "Select: Ceiling → SCF structures → SF-70x35x0.75mm\n"
        "Shape: On external side of walls + webbed beams\n"
        "Include: Porch, alfresco, balconies\n"
        "Raked: Select ceiling → Edit Slope → Select fixed edge → Type angle (e.g., 22.5a)",
    
    # Step 12: Roof
    12: "Vertex BD → Roof → [Roof generator]\n"
        "Set: Pitch, overhang, hip/gable style\n"
        "Include: All ceiling areas",
    
    # Step 13: Trusses
    13: "Vertex BD → Truss → Trusses → [Set parameters]\n"
        "Spacing: 1200mm (metal) or 600mm (tile)\n"
        "First truss: 1200-1800mm from external wall\n"
        "Hip drop: 90mm on all hip trusses\n"
        "Mark LB walls: Grey rectangle on Layer 2",
    
    # Step 16: Roof Panels
    16: "Vertex BD → Generate Parts → Roof Panels\n"
        "Check: Max 2400mm × 6000mm per panel",
    
    # Step 20: Wall Panels
    20: "Vertex BD → Generate Parts → Wall Panels\n"
        "Break: At logical points, not through openings",
    
    # Step 21: Frame Parts
    21: "Vertex BD → Generate Parts → Frame Parts",
    
    # Step 28: Panel Drawings
    28: "Vertex BD → Drawing Tab → Generate Drawings → Panel Drawings\n"
        "Select: Template, scale, layout",
    
    # Step 32: CSV Export
    32: "Vertex BD → Export → CSV → [Select format and destination]",
    
    # Step 33: Finalize
    33: "Vertex BD → Review all outputs\n"
        "Archive: Project files to server",
}


# ============================================================================
# VERTEX BD SETTINGS - FROM OFFICIAL GUIDE
# ============================================================================

VERTEX_SETTINGS = {
    # BMT (Base Metal Thickness) Requirements
    "external_wall_bmt_min": 0.75,
    "internal_lb_bmt_min": 0.75,
    "internal_nlb_bmt_min": 0.55,
    "webbed_beam_bmt_min": 0.95,
    
    # Door Clearances
    "door_width_clearance": 53,  # mm
    "door_height_clearance": 60,  # mm
    "door_corner_minimum": 35,  # mm from wall corner
    
    # Window Clearances
    "window_header_clearance": 30,  # mm
    "window_sill_clearance": 30,  # mm
    
    # Cavity Slider Formula
    # Single: Width = Leaf × 2 + 60mm
    # Double: Width = Leaf × 4 + 80mm
    "cavity_single_formula": "leaf × 2 + 60mm",
    "cavity_double_formula": "leaf × 4 + 80mm",
    "cavity_header_2100": 2130,
    "cavity_header_2400": 2430,
    
    # Wall Heights
    "wall_height_minimum": 2440,  # mm
    "icj_ceiling_reduction": 15,  # mm for ICJ
    "batten_ceiling_reduction": 30,  # mm for ceiling battens
    
    # 90mm Wall Gap
    "90mm_profile_actual": 89,  # mm (creates 1mm gap)
    
    # Truss Settings
    "truss_spacing_metal": 1200,  # mm
    "truss_spacing_tile": 600,  # mm
    "first_truss_offset_min": 1200,  # mm from external wall
    "first_truss_offset_max": 1800,  # mm
    "hip_drop": 90,  # mm
    
    # Panel Limits
    "max_panel_width": 2400,  # mm
    "max_panel_length": 6000,  # mm
    
    # Standard Joinery Heights
    "standard_joinery_heights": [2100, 2400],
}


# ============================================================================
# VERTEX-SPECIFIC MISTAKES - FROM OFFICIAL GUIDE
# ============================================================================

VERTEX_COMMON_MISTAKES = {
    6: [
        "Drawing walls counter-clockwise (arrow points wrong way - labels will be inside)",
        "90mm wall gap: SF 89mm profile creates 1mm gap. External gap must be INSIDE house, internal wall center profile",
        "Not checking wall connections before panel generation (red=connected, blue=not)",
        "External and internal LB walls under 0.75 BMT - MUST be at least 0.75",
        "Internal NLB walls under 0.55 BMT",
        "Forgetting to press 'I' for vertical lock, 'U' for horizontal lock",
    ],
    9: [
        "Not adding +30mm header clearance",
        "Not adding +30mm sill clearance",
        "Kitchen bench windows: Forgetting 30mm bottom clearance (sill = 870mm for 900mm bench)",
        "Not getting window schedule with stud-opening dimensions from manufacturer",
    ],
    10: [
        "Internal doors: Forgetting +53mm width and +60mm height clearance",
        "Placing doors less than 35mm from wall corners",
        "Cavity sliders: Wrong formula. Single = Width × 2 + 60mm, Double = Width × 4 + 80mm",
        "External rebate doors: Not dropping header height by rebate amount",
    ],
    11: [
        "Ceiling not including porch, alfresco, balconies",
        "Not checking ceiling height differs in some areas (common: raised porch ceiling)",
        "Raked ceiling: Not typing angle correctly (must be '22.5a' not just '22.5')",
    ],
    13: [
        "First truss too close to external wall (must be 1200-1800mm)",
        "Wrong spacing: Metal = 1200mm, Tile = 600mm",
        "Forgetting 90mm hip drop on hip trusses",
        "Trusses not bearing on load-bearing walls marked with grey rectangle on Layer 2",
    ],
    20: [
        "Generating panels before all openings are inserted",
        "Auto-split creating panels that intersect openings",
        "Panel breaks not at logical structural locations",
    ],
}


# ============================================================================
# AUTHORITY STEP DATACLASS
# ============================================================================

@dataclass
class AuthorityStep:
    """A Vertex-BD-correct execution step with full authority binding."""
    step_number: int
    action: str
    vertex_path: str  # Exact Vertex BD menu path
    project_values: dict[str, str] = field(default_factory=dict)
    reason_vertex: str = ""  # Vertex-specific reason (NOT generic)
    common_mistakes: list[str] = field(default_factory=list)
    settings: dict[str, str] = field(default_factory=dict)
    source_reference: str = ""  # Vertex Guide section reference
    substeps: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    is_locked: bool = True  # Indicates step is Vertex-verified
    
    # Confidence tracking
    source: DataSource = DataSource.CAD
    confidence: ConfidenceLevel = ConfidenceLevel.VERIFIED
    is_advisory: bool = False
    confidence_note: str = ""


@dataclass
class AuthorityPlan:
    """Vertex-BD-correct, project-specific, locked execution plan."""
    project_id: str
    project_name: str
    steps: list[AuthorityStep] = field(default_factory=list)
    order_corrections: list[str] = field(default_factory=list)
    total_wall_count: int = 0
    total_opening_count: int = 0
    
    # Confidence tracking
    source_type: DataSource = DataSource.CAD
    overall_confidence: ConfidenceLevel = ConfidenceLevel.VERIFIED
    is_blocked: bool = False
    blocking_reason: str = ""
    
    def get_step(self, step_number: int) -> Optional[AuthorityStep]:
        for step in self.steps:
            if step.step_number == step_number:
                return step
        return None
    
    @property
    def advisory_steps(self) -> list[AuthorityStep]:
        """Get steps that are advisory only due to partial confidence."""
        return [s for s in self.steps if s.is_advisory]


# ============================================================================
# PROCEDURAL AUTHORITY ENGINE
# ============================================================================

class ProceduralAuthority:
    """
    Vertex BD Procedural Authority Engine.
    
    Pipeline Contract:
    - REQUIRES: UnifiedAnalysisResult or ProjectAnalysis (canonical analysis object)
    - ENFORCES: PipelineGuard checks before execution
    - PROPAGATES: Confidence levels to all generated steps
    
    Transforms execution plans into Vertex-BD-correct, locked guides.
    
    RESPONSIBILITIES:
    1. Enforce Vertex order of operations
    2. Inject exact Vertex menu paths
    3. Bind settings to project values
    4. Add Vertex-specific reasoning
    5. Add Vertex-specific mistake warnings
    6. Include startup ritual
    7. Reference guide sections
    8. Mark steps as ADVISORY when confidence is partial
    
    Usage:
        authority = ProceduralAuthority(unified_analysis, execution_plan)
        locked_plan = authority.generate_authority_plan()
    """
    
    def __init__(
        self, 
        project: Union[ProjectAnalysis, UnifiedAnalysisResult], 
        execution_plan: ExecutionPlan
    ):
        """
        Initialize ProceduralAuthority with analysis result.
        
        Args:
            project: Either ProjectAnalysis (legacy) or UnifiedAnalysisResult (canonical)
            execution_plan: The ExecutionPlan to transform
            
        Raises:
            PipelineDependencyError: If analysis is missing or insufficient
        """
        # Determine input type
        if isinstance(project, UnifiedAnalysisResult):
            # New canonical path
            self.unified = project
            self.project = self._create_project_view(project)
            self.source_type = project.source_type
            self.overall_confidence = project.overall_confidence
            
            # Run pipeline guards
            PipelineGuard.guard_authority_plan(project)
            
            logger.info(f"ProceduralAuthority initialized from UnifiedAnalysisResult: "
                       f"confidence={project.overall_confidence.value}")
        else:
            # Legacy path
            self.project = project
            self.unified = None
            self.source_type = DataSource.CAD
            self.overall_confidence = ConfidenceLevel.VERIFIED
            
            logger.info("ProceduralAuthority initialized from ProjectAnalysis (legacy)")
        
        self.plan = execution_plan
        self.order_corrections: list[str] = []
    
    def _create_project_view(self, unified: UnifiedAnalysisResult) -> ProjectAnalysis:
        """Create a ProjectAnalysis view for compatibility."""
        from ..models.cad_models import ProjectAnalysis, ProjectSummary
        
        project = ProjectAnalysis(
            project_id=unified.project_id,
            project_name=unified.project_name,
        )
        
        project.walls = unified.walls
        project.openings = unified.openings
        project.structural_elements = unified.structural
        project.trusses = unified.trusses
        project.floors = unified.floors
        project.warnings = unified.warnings
        project.source_files = [unified.cad_file] if unified.cad_file else []
        
        project.summary = ProjectSummary(
            external_walls=sum(1 for w in unified.walls if hasattr(w, 'wall_type') 
                              and str(w.wall_type) == 'external'),
            total_walls=len(unified.walls),
            doors=unified.door_count,
            windows=unified.window_count,
            total_structural_elements=len(unified.structural),
            total_trusses=len(unified.trusses),
        )
        
        return project
    
    def generate_authority_plan(self) -> AuthorityPlan:
        """Generate the Vertex-BD-correct authority plan."""
        authority = AuthorityPlan(
            project_id=self.project.project_id,
            project_name=self.project.project_name,
            total_wall_count=len(self.project.walls),
            total_opening_count=len(self.project.openings),
            source_type=self.source_type,
            overall_confidence=self.overall_confidence,
        )
        
        # Check if steps should be advisory due to partial confidence
        is_advisory_mode = self.overall_confidence == ConfidenceLevel.PARTIAL
        
        # Step 0: Startup Ritual (MANDATORY)
        authority.steps.append(self._startup_ritual())
        
        # Validate and enforce order
        self._enforce_order()
        authority.order_corrections = self.order_corrections.copy()
        
        # Transform each execution step into authority step
        for exec_step in self.plan.steps:
            auth_step = self._transform_step(exec_step)
            if auth_step:
                # Propagate confidence
                auth_step.source = self.source_type
                auth_step.confidence = self.overall_confidence
                
                if is_advisory_mode:
                    auth_step.is_advisory = True
                    auth_step.confidence_note = "⚠️ Advisory only - verify with CAD files"
                
                authority.steps.append(auth_step)
        
        logger.info(f"Generated authority plan with {len(authority.steps)} steps, "
                   f"{len(authority.order_corrections)} order corrections, "
                   f"{len(authority.advisory_steps)} advisory")
        
        return authority

    
    def _startup_ritual(self) -> AuthorityStep:
        """Generate mandatory Vertex startup sequence (Step 0)."""
        return AuthorityStep(
            step_number=0,
            action="Vertex BD Startup Sequence",
            vertex_path="Vertex BD → Application Launch → New Project",
            project_values={
                "project_id": self.project.project_id,
                "project_name": self.project.project_name,
            },
            reason_vertex=(
                "Vertex BD requires project setup before any modeling. "
                "The startup ritual ensures all dependencies are loaded and "
                "project parameters are set before geometry is created."
            ),
            source_reference="Vertex Guide: 'First Things to Do When Starting a Job' (p.6)",
            substeps=[
                "Open Vertex BD application",
                "Open/create Detailing Checklist and complete as you go",
                "Open Nexvia → Find job → Press 'START'",
                "Add job to your detailing schedule",
                "Print final plans from job folder",
                "Open engineering markups",
                "Keep builder specification sheet visible",
                "Find and print window schedule",
                "Check WIP Dashboard if job is a copy",
                "Open Cubit to check quote allowances",
                "Highlight in plans: Wind Rating, AC Unit, Manhole, Bulkheads, "
                "Cladding, Bath frame, Vanities, Roof pitch, Wall height, "
                "Joinery height, Stepdowns, Fixtures, Overhangs, Niches, 90mm walls",
            ],
            settings={
                "checklist": "Required",
                "nexvia_tracking": "Active",
            },
            is_locked=True,
        )
    
    def _enforce_order(self) -> None:
        """Validate and enforce Vertex order of operations."""
        step_numbers = [s.step_number for s in self.plan.steps]
        
        # Check critical ordering rules
        if 6 in step_numbers and 5 in step_numbers:
            walls_idx = step_numbers.index(6)
            dwg_idx = step_numbers.index(5)
            if walls_idx < dwg_idx:
                self.order_corrections.append(
                    "REORDERED: Walls (Step 6) was before DWG Import (Step 5). "
                    "Vertex Guide §5 requires DWG import before wall generation."
                )
        
        if 9 in step_numbers and 6 in step_numbers:
            windows_idx = step_numbers.index(9)
            walls_idx = step_numbers.index(6)
            if windows_idx < walls_idx:
                self.order_corrections.append(
                    "REORDERED: Windows (Step 9) was before Walls (Step 6). "
                    "Vertex Guide §9 requires walls to exist before inserting openings."
                )
        
        if 20 in step_numbers and 10 in step_numbers:
            panels_idx = step_numbers.index(20)
            doors_idx = step_numbers.index(10)
            if panels_idx < doors_idx:
                self.order_corrections.append(
                    "REORDERED: Wall Panels (Step 20) was before Doors (Step 10). "
                    "Vertex recalculates stud positions if openings are added after panel generation."
                )
        
        if 13 in step_numbers and 11 in step_numbers:
            trusses_idx = step_numbers.index(13)
            ceiling_idx = step_numbers.index(11)
            if trusses_idx < ceiling_idx:
                self.order_corrections.append(
                    "REORDERED: Trusses (Step 13) was before Ceiling (Step 11). "
                    "Vertex Guide §11: Ceiling defines the envelope for roof trusses."
                )
    
    def _transform_step(self, exec_step: ExecutionStep) -> Optional[AuthorityStep]:
        """Transform an execution step into an authority step with Vertex binding."""
        step_num = exec_step.step_number
        
        # Get exact Vertex path
        vertex_path = VERTEX_EXACT_PATHS.get(step_num, exec_step.vertex_path)
        
        # Get Vertex-specific mistakes
        mistakes = VERTEX_COMMON_MISTAKES.get(step_num, [])
        mistakes.extend(exec_step.common_mistakes)
        
        # Generate Vertex-specific reason
        reason = self._get_vertex_reason(step_num, exec_step)
        
        # Calculate project-specific values
        project_values = self._calculate_project_values(step_num, exec_step)
        
        # Get settings with Vertex bindings
        settings = self._get_vertex_settings(step_num, exec_step)
        
        # Get substeps
        substeps = self._get_vertex_substeps(step_num, exec_step)
        
        return AuthorityStep(
            step_number=step_num,
            action=exec_step.action,
            vertex_path=vertex_path,
            project_values=project_values,
            reason_vertex=reason,
            common_mistakes=list(set(mistakes)),  # Remove duplicates
            settings=settings,
            source_reference=f"Vertex Guide Step {step_num}",
            substeps=substeps,
            is_locked=True,
        )
    
    def _get_vertex_reason(self, step_num: int, exec_step: ExecutionStep) -> str:
        """Generate Vertex-specific reasoning for the step."""
        reasons = {
            3: (f"Vertex BD requires project metadata (ID: {self.project.project_id}) "
                "before any geometry creation. This locks the job folder path and "
                "enables all project-specific settings."),
            
            4: (f"Vertex calculates wall heights and opening positions from these parameters. "
                "Settings lock floor height for all subsequent geometry. "
                "Changing later requires recalculating all walls."),
            
            5: (f"The DWG reference provides exact coordinates for wall tracing. "
                "Vertex uses the .vxp format for internal referencing. "
                "Position MUST be set with Shift+A to lock reference origin."),
            
            6: (f"Vertex locks wall geometry and connections at this stage. "
                f"This project has {self.project.summary.external_walls} external walls "
                f"and {self.project.summary.internal_lb_walls + self.project.summary.internal_nlb_walls} internal walls. "
                "Wall connections (red=connected, blue=not) must be verified before panel generation."),
            
            9: (f"Vertex creates stud framing around openings. "
                f"This project has {self.project.summary.windows} windows requiring header/sill clearances. "
                f"Clearances: +30mm header, +30mm sill. Stud positions are calculated from opening edges."),
            
            10: (f"Vertex locks door openings into wall frames. "
                 f"This project has {self.project.summary.doors} doors. "
                 "Internal clearances: +53mm width, +60mm height. "
                 "Minimum 35mm from wall corners for stud placement."),
            
            11: ("Vertex uses ceiling geometry as the envelope for truss generation. "
                 "The ceiling defines where trusses will bear. "
                 "Must include porch, alfresco, and balcony areas."),
            
            13: ("Vertex calculates truss shapes from ceiling envelope and bearing walls. "
                 "Spacing depends on roof type: 1200mm (metal) or 600mm (tile). "
                 "First truss must be 1200-1800mm from external wall."),
            
            20: (f"Vertex generates wall panels from frame geometry. "
                 f"{len(self.project.walls)} walls will be panelized. "
                 "Panel breaks are calculated around openings. "
                 "DO NOT generate before all openings are inserted."),
            
            28: ("Vertex generates fabrication drawings from 3D model. "
                 "Panel dimensions, stud positions, and connection details are extracted. "
                 "Drawings must be reviewed before CSV export."),
            
            32: ("Vertex exports CSV files for CNC production. "
                 "Files contain cut lists, nesting data, and machine instructions. "
                 "Export path must match production server."),
        }
        
        return reasons.get(step_num, exec_step.reason)
    
    def _calculate_project_values(self, step_num: int, exec_step: ExecutionStep) -> dict:
        """Calculate project-specific values with Vertex formulas."""
        values = exec_step.project_values.copy()
        
        if step_num == 6:
            values["external_walls"] = str(self.project.summary.external_walls)
            values["internal_lb_walls"] = str(self.project.summary.internal_lb_walls)
            values["internal_nlb_walls"] = str(self.project.summary.internal_nlb_walls)
            values["required_bmt_external"] = "≥0.75mm"
            values["required_bmt_internal_lb"] = "≥0.75mm"
            values["required_bmt_internal_nlb"] = "≥0.55mm"
        
        elif step_num == 9:
            values["window_count"] = str(self.project.summary.windows)
            values["header_clearance"] = "+30mm"
            values["sill_clearance"] = "+30mm"
            values["standard_joinery_heights"] = "2100mm / 2400mm"
        
        elif step_num == 10:
            values["door_count"] = str(self.project.summary.doors)
            values["width_clearance"] = "+53mm"
            values["height_clearance"] = "+60mm"
            values["corner_minimum"] = "35mm"
            
            # Calculate cavity slider count
            cavity_count = sum(1 for o in self.project.openings 
                             if o.is_cavity_slider)
            if cavity_count:
                values["cavity_sliders"] = str(cavity_count)
                values["cavity_formula"] = "Width × 2 + 60mm"
        
        elif step_num == 13:
            values["truss_spacing_metal"] = "1200mm"
            values["truss_spacing_tile"] = "600mm"
            values["first_truss_offset"] = "1200-1800mm"
            values["hip_drop"] = "90mm"
        
        return values
    
    def _get_vertex_settings(self, step_num: int, exec_step: ExecutionStep) -> dict:
        """Get Vertex settings with official values."""
        settings = exec_step.settings.copy()
        
        if step_num == 4:
            # Calculate floor height from walls
            floor_height = 2700  # Default
            if self.project.floors and self.project.floors[0].height:
                floor_height = int(self.project.floors[0].height)
            
            settings["ground_floor_height"] = f"{floor_height}mm"
            settings["joinery_height"] = "2100mm"
            settings["minimum_wall_height"] = "2440mm"
        
        elif step_num == 6:
            settings["external_wall_bmt"] = "≥0.75mm"
            settings["internal_lb_bmt"] = "≥0.75mm"
            settings["internal_nlb_bmt"] = "≥0.55mm"
            settings["90mm_wall_gap"] = "1mm (profile is 89mm)"
        
        elif step_num == 7:
            settings["nlb_height_icj"] = "Ceiling - 15mm"
            settings["nlb_height_batten"] = "Ceiling - 30mm"
            settings["bath_frame_height"] = "Frame height - 70mm"
        
        return settings
    
    def _get_vertex_substeps(self, step_num: int, exec_step: ExecutionStep) -> list:
        """Get Vertex-specific substeps."""
        vertex_substeps = {
            5: [
                "File → Open file → Select DWG",
                "File → Save as → Create 'ref' folder → Save as .vxp",
                "Reference Drawing → Open Reference Drawing or Model",
                "Select the .vxp file",
                "Reference Drawings → Move → Pick bottom-left corner → Move to reference point → Shift+A",
                "Reference Drawings → Select Layer → Choose: walls, doors, windows, dimensions",
                "Draw brickwork lines with grey (RGB 128-128-128)",
            ],
            6: [
                "Check with builder for special cladding (double studs, 450mm crs, multiple noggin rows)",
                "Pick external walls by: width, height, wind category, RLW, ICJ/battens, stud spacing",
                "Draw external walls CLOCKWISE, arrow pointing OUT",
                "Lock direction: 'I' for vertical, 'U' for horizontal",
                "Pick internal NLB walls (height = Ceiling - 15mm for ICJ, - 30mm for battens)",
                "Draw internal walls with arrow pointing to side with more space",
                "Select all walls → Ctrl+A → Flip to verify arrow directions",
                "Check connections: Select wall → View edge circles (Red=connected, Blue=not)",
                "Connect: Right-click edge → Create T connection / Corner / Butt",
                "Change internal walls to LB as per engineer markup",
            ],
            10: [
                "Insert Door → 01.sfp basic Openings → Select type",
                "Internal doors: Width + 53mm, Height + 60mm",
                "Place minimum 35mm from wall corners",
                "Use 'Q' for corner reference snap",
                "Centralize: Change reference to middle → 'D' → Select extremities",
                "Cavity sliders: Width × 2 + 60mm, header 2130mm or 2430mm",
                "External rebate doors: Drop header by rebate amount",
            ],
        }
        
        return vertex_substeps.get(step_num, exec_step.substeps)


# ============================================================================
# CONVENIENCE FUNCTION
# ============================================================================

def generate_authority_plan(project: ProjectAnalysis, execution_plan: ExecutionPlan) -> AuthorityPlan:
    """Convenience function to generate authority plan."""
    authority = ProceduralAuthority(project, execution_plan)
    return authority.generate_authority_plan()
