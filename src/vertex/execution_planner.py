"""
Vertex BD Execution Planner

Generates a complete, project-specific Vertex BD execution guide
based on CAD analysis results and the Vertex Master Guide.

Pipeline Contract:
- REQUIRES: UnifiedAnalysisResult (canonical analysis object)
- ENFORCES: PipelineGuard checks before execution
- PROPAGATES: Confidence levels to all generated steps
"""

import logging
from dataclasses import dataclass, field
from typing import Optional, Union
from enum import Enum

from ..models.cad_models import ProjectAnalysis, WallType, OpeningType
from ..models.analysis_result import UnifiedAnalysisResult, ConfidenceLevel, DataSource
from ..pipeline_guard import PipelineGuard, PipelineDependencyError
from .knowledge_processor import get_knowledge_base, VertexStep

logger = logging.getLogger(__name__)


class StepRelevance(Enum):
    """Why a step is relevant to this project."""
    REQUIRED = "required"  # Always needed
    DETECTED = "detected"  # Based on detected elements
    CONDITIONAL = "conditional"  # May be needed
    SKIPPED = "skipped"  # Not applicable
    ADVISORY = "advisory"  # Partial confidence - advisory only


@dataclass
class ExecutionStep:
    """A single execution step with project-specific details."""
    step_number: int
    action: str
    vertex_path: str
    project_values: dict[str, str] = field(default_factory=dict)
    reason: str = ""
    common_mistakes: list[str] = field(default_factory=list)
    relevance: StepRelevance = StepRelevance.REQUIRED
    substeps: list[str] = field(default_factory=list)
    settings: dict[str, str] = field(default_factory=dict)
    
    # Confidence tracking
    source: DataSource = DataSource.CAD
    confidence: ConfidenceLevel = ConfidenceLevel.VERIFIED
    is_advisory: bool = False
    confidence_note: str = ""


@dataclass
class ExecutionPlan:
    """Complete project-specific execution plan."""
    project_id: str
    project_name: str
    steps: list[ExecutionStep] = field(default_factory=list)
    skipped_steps: list[int] = field(default_factory=list)
    summary: dict[str, int] = field(default_factory=dict)
    
    # Source tracking
    source_type: DataSource = DataSource.CAD
    overall_confidence: ConfidenceLevel = ConfidenceLevel.VERIFIED
    
    # Blocking status
    is_blocked: bool = False
    blocking_reason: str = ""
    
    def get_step(self, step_number: int) -> Optional[ExecutionStep]:
        """Get a specific step."""
        for step in self.steps:
            if step.step_number == step_number:
                return step
        return None
    
    @property
    def advisory_steps(self) -> list[ExecutionStep]:
        """Get steps that are advisory only due to partial confidence."""
        return [s for s in self.steps if s.is_advisory]
    
    @property
    def authoritative_steps(self) -> list[ExecutionStep]:
        """Get steps that have full confidence."""
        return [s for s in self.steps if not s.is_advisory]


class ExecutionPlanner:
    """
    Generates project-specific Vertex BD execution guides.
    
    Pipeline Contract:
    - REQUIRES: UnifiedAnalysisResult or ProjectAnalysis (canonical analysis object)
    - ENFORCES: PipelineGuard checks before execution
    - PROPAGATES: Confidence levels to all generated steps
    
    Unlike generic guidance, this planner:
    - Only includes steps relevant to the detected project
    - Provides exact values from CAD analysis
    - Explains WHY each step is needed for THIS project
    - Skips inapplicable steps with explanation
    - Marks steps as ADVISORY when confidence is partial
    
    Usage:
        planner = ExecutionPlanner(unified_analysis_result)
        plan = planner.generate_plan()
        
        for step in plan.steps:
            print(f"Step {step.step_number}: {step.action}")
            print(f"  Confidence: {step.confidence.icon}")
    """
    
    def __init__(self, project: Union[ProjectAnalysis, UnifiedAnalysisResult]):
        """
        Initialize ExecutionPlanner with analysis result.
        
        Args:
            project: Either ProjectAnalysis (legacy) or UnifiedAnalysisResult (canonical)
        
        Raises:
            PipelineDependencyError: If analysis is missing or insufficient
        """
        # Determine input type and set up accordingly
        if isinstance(project, UnifiedAnalysisResult):
            # New canonical path - use unified result directly
            self.unified = project
            self.project = self._create_project_view(project)
            self.source_type = project.source_type
            self.overall_confidence = project.overall_confidence
            
            # Run pipeline guards
            PipelineGuard.guard_execution_plan(project)
            
            logger.info(f"ExecutionPlanner initialized from UnifiedAnalysisResult: "
                       f"confidence={project.overall_confidence.value}, "
                       f"source={project.source_type.value}")
        else:
            # Legacy path - wrap in unified result
            self.project = project
            self.unified = None
            self.source_type = DataSource.CAD
            self.overall_confidence = ConfidenceLevel.VERIFIED
            
            logger.info(f"ExecutionPlanner initialized from ProjectAnalysis (legacy)")
        
        self.kb = get_knowledge_base()
        
        # Analyze project characteristics
        self._analyze_project()
    
    def _create_project_view(self, unified: UnifiedAnalysisResult) -> ProjectAnalysis:
        """Create a ProjectAnalysis view for compatibility with step generation."""
        # This allows existing step generation code to work unchanged
        # while still tracking confidence from unified result
        from ..models.cad_models import ProjectAnalysis, ProjectSummary
        
        # Create a minimal ProjectAnalysis from unified result
        project = ProjectAnalysis(
            project_id=unified.project_id,
            project_name=unified.project_name,
        )
        
        # Copy elements
        project.walls = unified.walls
        project.openings = unified.openings
        project.structural_elements = unified.structural
        project.trusses = unified.trusses
        project.floors = unified.floors
        project.warnings = unified.warnings
        project.source_files = [unified.cad_file] if unified.cad_file else []
        
        # Create summary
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
    
    def _analyze_project(self):
        """Pre-analyze project to determine which steps are relevant."""
        self.has_external_walls = self.project.summary.external_walls > 0
        self.has_internal_lb_walls = self.project.summary.internal_lb_walls > 0
        self.has_internal_nlb_walls = self.project.summary.internal_nlb_walls > 0
        self.has_doors = self.project.summary.doors > 0
        self.has_windows = self.project.summary.windows > 0
        self.has_trusses = self.project.summary.total_trusses > 0
        self.has_roof_panels = self.project.summary.total_roof_panels > 0
        self.has_multi_storey = len(self.project.floors) > 1
        self.has_structural_steel = self.project.summary.total_structural_elements > 0
        
        # Calculate wall statistics

        self.wall_thicknesses = set()
        self.wall_heights = set()
        for wall in self.project.walls:
            self.wall_thicknesses.add(wall.thickness)
            self.wall_heights.add(wall.height)
        
        # Calculate opening statistics
        self.door_sizes = []
        self.window_sizes = []
        for opening in self.project.openings:
            if opening.is_door:
                self.door_sizes.append((opening.width, opening.height))
            elif opening.is_window:
                self.window_sizes.append((opening.width, opening.height))
    
    def generate_plan(self) -> ExecutionPlan:
        """
        Generate the complete project-specific execution plan.
        
        Propagates confidence from analysis to plan and marks steps
        as advisory when working from PDF-only or partial confidence.
        
        Returns:
            ExecutionPlan with all relevant steps and confidence tracking
        """
        plan = ExecutionPlan(
            project_id=self.project.project_id,
            project_name=self.project.project_name,
            source_type=self.source_type,
            overall_confidence=self.overall_confidence,
        )
        
        # Check if steps should be advisory due to partial confidence
        is_advisory_mode = self.overall_confidence == ConfidenceLevel.PARTIAL
        
        # Generate each step
        all_steps = [
            self._step_1_open_template(),
            self._step_2_check_template(),
            self._step_3_create_job(),
            self._step_4_project_parameters(),
            self._step_5_import_dwg(),
            self._step_6_generate_walls(),
            self._step_7_bulkheads_bathframes(),
            self._step_8_concrete_slab(),
            self._step_9_insert_windows(),
            self._step_10_insert_doors(),
            self._step_11_ceiling(),
            self._step_12_roof_generator(),
            self._step_13_trusses(),
            self._step_14_structural_steel(),
            self._step_15_upper_floors(),
            self._step_16_roof_panels(),
            self._step_17_check_roof_panels(),
            self._step_18_wall_frames(),
            self._step_19_check_wall_frames(),
            self._step_20_generate_panels(),
            self._step_21_check_panels(),
            self._step_28_panel_drawings(),
            self._step_32_export_csv(),
            self._step_33_final_check(),
        ]
        
        # Filter and add steps with confidence tracking
        for step in all_steps:
            if step and step.relevance != StepRelevance.SKIPPED:
                # Set confidence and source from planner
                step.source = self.source_type
                step.confidence = self.overall_confidence
                
                # Mark as advisory if partial confidence
                if is_advisory_mode:
                    step.is_advisory = True
                    step.confidence_note = "⚠️ Advisory only - verify with CAD files"
                    if step.relevance == StepRelevance.DETECTED:
                        step.relevance = StepRelevance.ADVISORY
                
                plan.steps.append(step)
            elif step:
                plan.skipped_steps.append(step.step_number)
        
        # Update summary
        plan.summary = {
            "total_steps": len(plan.steps),
            "skipped_steps": len(plan.skipped_steps),
            "advisory_steps": len([s for s in plan.steps if s.is_advisory]),
            "walls": len(self.project.walls),
            "doors": self.project.summary.doors,
            "windows": self.project.summary.windows,
        }
        
        logger.info(f"Generated execution plan with {len(plan.steps)} steps "
                   f"({len(plan.skipped_steps)} skipped, "
                   f"{plan.summary['advisory_steps']} advisory)")
        
        return plan

    
    # ==================== STEP GENERATORS ====================
    
    def _step_1_open_template(self) -> ExecutionStep:
        """Step 1: Open appropriate template."""
        return ExecutionStep(
            step_number=1,
            action="Open Vertex BD and select appropriate template",
            vertex_path="File >> New >> Templates",
            reason="Start with correct template based on project type and wind category",
            relevance=StepRelevance.REQUIRED,
            substeps=[
                "Open Vertex BD application",
                "File >> New from Template",
                "Select template matching project wind category",
            ],
        )
    
    def _step_2_check_template(self) -> ExecutionStep:
        """Step 2: Verify template settings."""
        return ExecutionStep(
            step_number=2,
            action="Verify template library and settings",
            vertex_path="Settings >> Design Settings >> Wall Database",
            reason="Ensure correct wall types are available for project requirements",
            relevance=StepRelevance.REQUIRED,
            settings={
                "wall_database": "Check external and internal wall types",
                "wind_category": "Verify matches project location",
            },
        )
    
    def _step_3_create_job(self) -> ExecutionStep:
        """Step 3: Create the job."""
        return ExecutionStep(
            step_number=3,
            action="Create new job with project details",
            vertex_path="Project Properties >> Project ID, Name",
            project_values={
                "project_id": self.project.project_id,
                "project_name": self.project.project_name,
            },
            reason=f"Set up job for {self.project.project_name} with correct identifiers",
            relevance=StepRelevance.REQUIRED,
            substeps=[
                f"Enter Project ID: {self.project.project_id}",
                f"Enter Project Name: {self.project.project_name}",
                "Save project to job folder",
            ],
        )
    
    def _step_4_project_parameters(self) -> ExecutionStep:
        """Step 4: Set project parameters."""
        # Determine floor height from analysis
        floor_height = 2700  # Default
        if self.project.floors and self.project.floors[0].height:
            floor_height = int(self.project.floors[0].height)
        elif self.wall_heights:
            floor_height = max(self.wall_heights)
        
        return ExecutionStep(
            step_number=4,
            action="Configure project parameters",
            vertex_path="Settings >> Design Settings >> Project Parameters",
            project_values={
                "ground_floor_height": f"{floor_height}mm",
                "joinery_height": "2100mm",
                "default_wall_height": f"{floor_height}mm",
            },
            reason=f"Set floor height to {floor_height}mm based on analyzed wall heights",
            relevance=StepRelevance.REQUIRED,
            substeps=[
                f"Set Ground Floor Height: {floor_height}mm",
                "Set Joinery Height: 2100mm (standard)",
                "Set First Floor Height if applicable",
            ],
            settings={
                "floor_height": f"{floor_height}",
                "joinery_height": "2100",
            },
        )
    
    def _step_5_import_dwg(self) -> ExecutionStep:
        """Step 5: Import DWG reference."""
        source_file = self.project.source_files[0] if self.project.source_files else "project.dwg"
        
        return ExecutionStep(
            step_number=5,
            action="Import DWG as reference drawing",
            vertex_path="File >> Open >> Reference Drawing >> Open Reference Drawing or Model",
            project_values={
                "source_file": source_file,
            },
            reason=f"Import {source_file} to trace walls and openings accurately",
            relevance=StepRelevance.REQUIRED,
            substeps=[
                f"Open DWG file: {source_file}",
                "Save as .vxp in 'ref' folder",
                "Reference Drawing >> Open Reference Drawing or Model",
                "Select saved .vxp file",
                "Move to reference point (bottom-left corner)",
                "Press Shift+A to confirm position",
                "Select relevant layers (walls, doors, windows, dimensions)",
            ],
            common_mistakes=[
                "Not saving as .vxp before referencing",
                "Forgetting to position reference at correct origin",
                "Selecting too many layers (slow performance)",
            ],
        )
    
    def _step_6_generate_walls(self) -> ExecutionStep:
        """Step 6: Generate walls."""
        if not self.project.walls:
            return ExecutionStep(
                step_number=6,
                action="Generate walls",
                vertex_path="Wall Tool",
                relevance=StepRelevance.SKIPPED,
                reason="No walls detected in project analysis",
            )
        
        # Analyze wall types
        external_count = self.project.summary.external_walls
        internal_lb = self.project.summary.internal_lb_walls
        internal_nlb = self.project.summary.internal_nlb_walls
        
        thicknesses = sorted(self.wall_thicknesses) if self.wall_thicknesses else [90]
        
        return ExecutionStep(
            step_number=6,
            action="Generate external and internal walls",
            vertex_path="Wall >> Select Wall Type >> Draw",
            project_values={
                "external_walls": str(external_count),
                "internal_load_bearing": str(internal_lb),
                "internal_non_load_bearing": str(internal_nlb),
                "wall_thicknesses": ", ".join(f"{t}mm" for t in thicknesses),
                "total_walls": str(len(self.project.walls)),
            },
            reason=f"Project has {external_count} external walls, {internal_lb} load-bearing internal, "
                   f"and {internal_nlb} non-load-bearing internal walls to create",
            relevance=StepRelevance.DETECTED,
            substeps=[
                f"Draw {external_count} EXTERNAL walls first (clockwise, arrow pointing out)",
                "Press 'I' for vertical lock, 'U' for horizontal lock",
                f"Draw {internal_lb} INTERNAL LOAD-BEARING walls if any",
                f"Draw {internal_nlb} INTERNAL NON-LOAD-BEARING walls",
                "Check connections: red = connected, blue = not connected",
                "Create T/corner connections as needed",
                "Verify all dimensions match architectural plans",
            ],
            settings={
                "external_bmt": "0.75mm minimum",
                "internal_lb_bmt": "0.75mm minimum",
                "internal_nlb_bmt": "0.55mm typical",
            },
            common_mistakes=[
                "Drawing walls counter-clockwise (arrow points wrong way)",
                "Forgetting to check wall connections before panelizing",
                "90mm wall creates 1mm gap with 89mm SF profile",
                "Not matching wall heights to architectural plans",
            ],
        )
    
    def _step_7_bulkheads_bathframes(self) -> ExecutionStep:
        """Step 7: Bulkheads and bath frames."""
        # Check if project has bathrooms or specific wall heights
        has_special_walls = any(
            w.height != 2700 and w.height != 2655 
            for w in self.project.walls
        )
        
        if not has_special_walls:
            return ExecutionStep(
                step_number=7,
                action="Add bulkheads and bath frames",
                vertex_path="Wall >> Bulkhead / Bath Frame",
                relevance=StepRelevance.CONDITIONAL,
                reason="Consider adding if project has bathrooms or lowered ceiling areas",
            )
        
        return ExecutionStep(
            step_number=7,
            action="Create bulkheads and bath frames",
            vertex_path="Wall >> Bulkhead Type >> Draw at reduced height",
            project_values={
                "special_height_walls": str(sum(1 for w in self.project.walls 
                                                if w.height not in [2700, 2655])),
            },
            reason="Project has walls with non-standard heights requiring bulkheads",
            relevance=StepRelevance.DETECTED,
            substeps=[
                "Identify bathroom and low-ceiling areas",
                "Select bulkhead wall type",
                "Draw at 2400mm or specified height",
                "Connect to standard walls",
            ],
        )
    
    def _step_8_concrete_slab(self) -> ExecutionStep:
        """Step 8: Concrete slab."""
        return ExecutionStep(
            step_number=8,
            action="Define concrete slab and step-downs",
            vertex_path="Floor >> Slab >> Draw floor boundary",
            reason="Define floor platform for all walls to sit on",
            relevance=StepRelevance.REQUIRED,
            substeps=[
                "Floor >> Slab tool",
                "Trace around external wall perimeter",
                "Define step-down areas for wet rooms if needed",
                "Set slab thickness (typically 100mm)",
            ],
        )
    
    def _step_9_insert_windows(self) -> ExecutionStep:
        """Step 9: Insert windows."""
        if not self.has_windows:
            return ExecutionStep(
                step_number=9,
                action="Insert windows",
                vertex_path="Insert Window",
                relevance=StepRelevance.SKIPPED,
                reason="No windows detected in project analysis",
            )
        
        # Analyze window sizes
        unique_sizes = set(self.window_sizes)
        
        return ExecutionStep(
            step_number=9,
            action="Insert all windows into walls",
            vertex_path="Insert >> Window >> Select type >> Place in wall",
            project_values={
                "window_count": str(self.project.summary.windows),
                "unique_sizes": str(len(unique_sizes)),
                "sizes_detected": ", ".join(f"{w}x{h}mm" for w, h in sorted(unique_sizes)[:5]),
            },
            reason=f"Project has {self.project.summary.windows} windows to insert with "
                   f"{len(unique_sizes)} unique sizes",
            relevance=StepRelevance.DETECTED,
            substeps=[
                "For each window in schedule:",
                "  Insert >> Window",
                "  Set width and height from schedule",
                "  Add +30mm to header height (clearance)",
                "  Add +30mm to sill height (clearance)", 
                "  Click wall at correct position",
                "Verify all windows match architectural plans",
            ],
            settings={
                "header_clearance": "+30mm",
                "sill_clearance": "+30mm",
                "default_header_height": "2130mm",
            },
            common_mistakes=[
                "Forgetting +30mm clearances for framing",
                "Placing windows too close to wall corners",
                "Not matching window sizes to schedule",
            ],
        )
    
    def _step_10_insert_doors(self) -> ExecutionStep:
        """Step 10: Insert doors."""
        if not self.has_doors:
            return ExecutionStep(
                step_number=10,
                action="Insert doors",
                vertex_path="Insert Door",
                relevance=StepRelevance.SKIPPED,
                reason="No doors detected in project analysis",
            )
        
        # Analyze door types
        external_doors = sum(1 for o in self.project.openings 
                           if o.opening_type == OpeningType.DOOR_EXTERNAL)
        internal_doors = sum(1 for o in self.project.openings 
                            if o.opening_type == OpeningType.DOOR_INTERNAL)
        cavity_sliders = sum(1 for o in self.project.openings
                            if o.is_cavity_slider)
        
        return ExecutionStep(
            step_number=10,
            action="Insert all doors into walls",
            vertex_path="Insert >> Door >> Select type >> Place in wall",
            project_values={
                "total_doors": str(self.project.summary.doors),
                "external_doors": str(external_doors),
                "internal_doors": str(internal_doors),
                "cavity_sliders": str(cavity_sliders),
            },
            reason=f"Project has {self.project.summary.doors} doors: {external_doors} external, "
                   f"{internal_doors} internal, {cavity_sliders} cavity sliders",
            relevance=StepRelevance.DETECTED,
            substeps=[
                "For each door in schedule:",
                "  Insert >> Door",
                "  Add +53mm to door width (frame clearance)",
                "  Add +60mm to door height (frame clearance)",
                "  Check minimum 35mm from wall corners",
                "For cavity sliders: allow extra 25mm at header",
                "Verify all doors match architectural plans",
            ],
            settings={
                "width_clearance": "+53mm",
                "height_clearance": "+60mm",
                "corner_minimum": "35mm",
                "cavity_slider_header_extra": "+25mm",
            },
            common_mistakes=[
                "Forgetting +53mm width and +60mm height clearances",
                "Placing doors less than 35mm from corners",
                "Not accounting for cavity slider extra clearance",
                "Mixing up swing directions",
            ],
        )
    
    def _step_11_ceiling(self) -> ExecutionStep:
        """Step 11: Create ceiling."""
        return ExecutionStep(
            step_number=11,
            action="Define ceiling envelope",
            vertex_path="Ceiling >> Draw ceiling boundary",
            reason="Ceiling defines the envelope for roof truss generation",
            relevance=StepRelevance.REQUIRED,
            substeps=[
                "Ceiling tool >> Select type",
                "Trace around external wall perimeter",
                "Include any extensions/porches",
                "Set ceiling height (ground floor height - bulkhead allowance)",
            ],
        )
    
    def _step_12_roof_generator(self) -> ExecutionStep:
        """Step 12: Generate roof."""
        return ExecutionStep(
            step_number=12,
            action="Generate roof geometry",
            vertex_path="Roof >> Roof Generator >> Define slopes and overhangs",
            reason="Roof geometry determines truss shapes, panel layouts, and building form",
            relevance=StepRelevance.REQUIRED,
            substeps=[
                "Roof >> Roof Generator",
                "Set roof pitch (typically 22.5° for metal, 25° for tile)",
                "Set eave overhang (typically 450-600mm)",
                "Generate roof from ceiling boundary",
                "Check 3D view for correct roof shape",
            ],
            settings={
                "metal_roof_pitch": "22.5°",
                "tile_roof_pitch": "25°",
                "typical_eave_overhang": "450-600mm",
            },
        )
    
    def _step_13_trusses(self) -> ExecutionStep:
        """Step 13: Generate trusses."""
        return ExecutionStep(
            step_number=13,
            action="Generate roof trusses",
            vertex_path="Truss >> Trusses >> Set parameters >> Generate",
            project_values={
                "estimated_trusses": str(max(1, len(self.project.walls) // 3)),
            },
            reason="Trusses support roof load and must be correctly spaced over bearing walls",
            relevance=StepRelevance.REQUIRED,
            substeps=[
                "Go to Roof Layout 2D",
                "Mark load-bearing walls with grey rectangle on layer 2",
                "Truss >> Trusses",
                "Set Label Type: T, Panel: TRUSS",
                "Set spacing: 1200mm for metal, 600mm for tile",
                "Select roof slopes (above) then ceiling (below)",
                "Select bearing wall range to generate",
                "First truss: 1200-1800mm from external wall",
                "Shuffle trusses around manhole and AC return",
                "Apply 90mm hip drop to all trusses",
                "Check 3D for shallow or complex trusses",
            ],
            settings={
                "metal_spacing": "1200mm",
                "tile_spacing": "600mm",
                "hip_drop": "90mm",
                "first_truss_offset": "1200-1800mm from wall",
            },
            common_mistakes=[
                "Trusses not bearing on load-bearing walls",
                "Spacing too wide for roof type",
                "Forgetting hip drop on hip trusses",
                "First truss too close to external wall",
            ],
        )
    
    def _step_14_structural_steel(self) -> ExecutionStep:
        """Step 14: Structural steel."""
        if not self.has_structural_steel and not any(
            w.wall_type == WallType.INTERNAL_LOAD_BEARING for w in self.project.walls
        ):
            return ExecutionStep(
                step_number=14,
                action="Add structural steel",
                vertex_path="Component >> Profile",
                relevance=StepRelevance.CONDITIONAL,
                reason="Add if long spans or point loads require steel support",
            )
        
        return ExecutionStep(
            step_number=14,
            action="Add structural steel components",
            vertex_path="Component >> Profile >> Steel sections",
            project_values={
                "structural_elements": str(self.project.summary.total_structural_elements),
            },
            reason="Structural steel provides load paths that cannot be achieved with wall frames alone",
            relevance=StepRelevance.DETECTED,
            substeps=[
                "Identify locations requiring steel (engineer's drawings)",
                "Component >> Profile",
                "Select appropriate steel section",
                "Place at specified locations",
                "Check connections to walls and trusses",
            ],
        )
    
    def _step_15_upper_floors(self) -> ExecutionStep:
        """Step 15: Upper floors if multi-storey."""
        if not self.has_multi_storey:
            return ExecutionStep(
                step_number=15,
                action="Create upper floors",
                vertex_path="Building Navigator",
                relevance=StepRelevance.SKIPPED,
                reason="Single-storey project - no upper floors required",
            )
        
        return ExecutionStep(
            step_number=15,
            action="Create upper floor levels",
            vertex_path="Building Navigator >> Add Floor >> Repeat Steps 6-14",
            project_values={
                "floor_count": str(len(self.project.floors)),
            },
            reason=f"Project has {len(self.project.floors)} floors requiring separate modeling",
            relevance=StepRelevance.DETECTED,
            substeps=[
                "Building Navigator >> Add new floor",
                "Set floor height from architectural plans",
                "Repeat wall generation (Step 6)",
                "Repeat opening insertion (Steps 9-10)",
                "Add floor joists/cassettes",
                "Continue with ceiling and roof",
            ],
        )
    
    def _step_16_roof_panels(self) -> ExecutionStep:
        """Step 16: Generate roof panels."""
        return ExecutionStep(
            step_number=16,
            action="Generate roof panels",
            vertex_path="Panel Break >> Generate Panels >> Roof",
            reason="Roof panels are manufactured units that must fit transport limits",
            relevance=StepRelevance.REQUIRED,
            substeps=[
                "Check roof is complete in 3D",
                "Panel Break >> Define break locations", 
                "Generate Panels >> Roof",
                "Verify panels don't exceed 2400mm x 6000mm",
                "Check panel numbering sequence",
            ],
            settings={
                "max_panel_width": "2400mm",
                "max_panel_length": "6000mm",
            },
        )
    
    def _step_17_check_roof_panels(self) -> ExecutionStep:
        """Step 17: Check roof panels."""
        return ExecutionStep(
            step_number=17,
            action="Verify roof panels",
            vertex_path="3D View >> Check panels >> Resolve errors",
            reason="Ensure all roof panels are manufacturable and correctly sized",
            relevance=StepRelevance.REQUIRED,
        )
    
    def _step_18_wall_frames(self) -> ExecutionStep:
        """Step 18: Generate wall frames."""
        return ExecutionStep(
            step_number=18,
            action="Generate wall frames",
            vertex_path="Generate Parts >> Wall Frames",
            project_values={
                "wall_count": str(len(self.project.walls)),
            },
            reason=f"Generate framing for {len(self.project.walls)} walls detected in project",
            relevance=StepRelevance.REQUIRED,
        )
    
    def _step_19_check_wall_frames(self) -> ExecutionStep:
        """Step 19: Check wall frames."""
        return ExecutionStep(
            step_number=19,
            action="Verify wall frames",
            vertex_path="3D View >> Check frames >> Resolve errors",
            reason="Ensure all wall frames are correctly generated with proper connections",
            relevance=StepRelevance.REQUIRED,
        )
    
    def _step_20_generate_panels(self) -> ExecutionStep:
        """Step 20: Generate wall panels."""
        return ExecutionStep(
            step_number=20,
            action="Generate wall panels",
            vertex_path="Generate Parts >> Wall Panels",
            project_values={
                "wall_count": str(len(self.project.walls)),
            },
            reason="Wall panels are the final frame units sent to site for assembly",
            relevance=StepRelevance.REQUIRED,
            substeps=[
                "Generate Parts >> Wall Panels",
                "Check panel breaks at logical locations",
                "Verify panels don't intersect with openings",
                "Ensure panel weights are within handling limits",
            ],
        )
    
    def _step_21_check_panels(self) -> ExecutionStep:
        """Step 21: Final panel check."""
        return ExecutionStep(
            step_number=21,
            action="Final panel verification",
            vertex_path="3D View >> Check all panels",
            reason="Final check before drawing and export generation",
            relevance=StepRelevance.REQUIRED,
        )
    
    def _step_28_panel_drawings(self) -> ExecutionStep:
        """Step 28: Generate panel drawings."""
        return ExecutionStep(
            step_number=28,
            action="Generate panel drawings",
            vertex_path="Drawing Tab >> Generate Drawings >> Panel Drawings",
            reason="Panel drawings provide fabrication details for manufacturing",
            relevance=StepRelevance.REQUIRED,
            substeps=[
                "Drawing Tab >> Generate Drawings",
                "Select Panel Drawings",
                "Choose drawing template",
                "Generate for all panels",
                "Review each drawing for completeness",
            ],
        )
    
    def _step_32_export_csv(self) -> ExecutionStep:
        """Step 32: Export CSV files."""
        return ExecutionStep(
            step_number=32,
            action="Export CSV files for CNC",
            vertex_path="Export >> CSV >> Select format and destination",
            reason="CSV files drive CNC machines and provide cut lists for production",
            relevance=StepRelevance.REQUIRED,
            substeps=[
                "Export >> CSV",
                "Select output folder",
                "Choose machine format",
                "Export all components",
                "Verify file count matches expected",
            ],
        )
    
    def _step_33_final_check(self) -> ExecutionStep:
        """Step 33: Final project check."""
        return ExecutionStep(
            step_number=33,
            action="Final project verification",
            vertex_path="Review all outputs",
            project_values={
                "total_walls": str(len(self.project.walls)),
                "total_openings": str(len(self.project.openings)),
                "warnings": str(len(self.project.warnings)),
            },
            reason="Ensure all outputs are complete and correct before releasing to production",
            relevance=StepRelevance.REQUIRED,
            substeps=[
                "Review 3D model for visual errors",
                "Check all panel count matches expected",
                "Verify drawing package is complete",
                "Confirm CSV files generated correctly",
                "Archive project files",
            ],
        )


def generate_execution_plan(project: ProjectAnalysis) -> ExecutionPlan:
    """Convenience function to generate execution plan."""
    planner = ExecutionPlanner(project)
    return planner.generate_plan()
