"""
Guidance Generator Module

Generates step-by-step Vertex BD guidance with reasoning.
"""

import logging
from dataclasses import dataclass, field
from typing import Optional

from ..models.cad_models import ProjectAnalysis
from .knowledge_processor import get_knowledge_base, VertexStep
from .checklist_generator import ChecklistItem

logger = logging.getLogger(__name__)


@dataclass
class GuidanceStep:
    """A single guidance step with full context."""
    step_number: int
    title: str
    
    # Why this step
    reason: str
    
    # How to do it
    vertex_module: str
    vertex_path: str
    settings: dict[str, str] = field(default_factory=dict)
    
    # Project-specific values
    project_values: dict[str, str] = field(default_factory=dict)
    
    # Substeps
    substeps: list[str] = field(default_factory=list)
    
    # Warnings
    warnings: list[str] = field(default_factory=list)
    common_mistakes: list[str] = field(default_factory=list)


class GuidanceGenerator:
    """
    Generates detailed step-by-step Vertex BD guidance.
    
    Unlike the checklist (which is task-oriented), guidance provides
    detailed HOW-TO instructions with reasoning.
    
    Usage:
        generator = GuidanceGenerator(project)
        
        # Get guidance for a specific step
        guidance = generator.get_step_guidance(6)  # Wall generation
        print(guidance.reason)  # Why we do this
        print(guidance.vertex_path)  # How to navigate
    """
    
    def __init__(self, project: ProjectAnalysis):
        self.project = project
        self.kb = get_knowledge_base()
    
    def get_step_guidance(self, step_number: int) -> Optional[GuidanceStep]:
        """
        Get detailed guidance for a specific step.
        
        Args:
            step_number: Vertex BD manual step number
            
        Returns:
            GuidanceStep with full instructions
        """
        kb_step = self.kb.get_step(step_number)
        if not kb_step:
            return None
        
        return self._generate_step_guidance(kb_step)
    
    def get_all_guidance(self) -> list[GuidanceStep]:
        """Get guidance for all steps."""
        guidance = []
        for step in self.kb.get_all_steps():
            g = self._generate_step_guidance(step)
            if g:
                guidance.append(g)
        return guidance
    
    def get_guidance_for_checklist_item(
        self, 
        item: ChecklistItem
    ) -> GuidanceStep:
        """
        Generate guidance for a checklist item.
        
        Args:
            item: ChecklistItem to generate guidance for
            
        Returns:
            GuidanceStep with project-specific values
        """
        return GuidanceStep(
            step_number=item.step_number,
            title=item.title,
            reason=self._get_reason_for_step(item.step_number),
            vertex_module=self._get_module_for_step(item.step_number),
            vertex_path=item.vertex_path,
            settings=dict(item.inputs),
            project_values=dict(item.inputs),
            substeps=self._get_substeps_for_step(item.step_number),
            warnings=item.notes,
            common_mistakes=item.common_mistakes,
        )
    
    def _generate_step_guidance(self, kb_step: VertexStep) -> GuidanceStep:
        """Generate guidance from a knowledge base step."""
        return GuidanceStep(
            step_number=kb_step.step_number,
            title=kb_step.title,
            reason=self._get_reason_for_step(kb_step.step_number),
            vertex_module=self._get_module_for_step(kb_step.step_number),
            vertex_path=self._get_main_path(kb_step),
            settings=self._get_project_settings(kb_step.step_number),
            project_values=self._get_project_values(kb_step.step_number),
            substeps=self._get_substeps(kb_step),
            warnings=kb_step.notes,
            common_mistakes=kb_step.common_mistakes,
        )
    
    def _get_reason_for_step(self, step_number: int) -> str:
        """Get the WHY for a step."""
        reasons = {
            3: "A properly configured job ensures all drawings and exports have correct project information.",
            4: "Project parameters define base heights that all walls and elements reference.",
            5: "The DWG reference provides accurate geometry for wall placement and dimensioning.",
            6: "Walls form the structural skeleton. External walls must be drawn first as they define the building envelope.",
            7: "Bulkheads and bath frames are specialty walls that require specific heights and positioning.",
            8: "The concrete slab defines the floor platform and step-down areas for wet rooms.",
            9: "Windows must be inserted with correct clearances (+30mm header/sill) for proper framing.",
            10: "Doors require specific clearances (+53mm width, +60mm height) and minimum 35mm from corners.",
            11: "The ceiling defines the envelope for roof truss generation.",
            12: "The roof geometry determines truss shapes, panel layouts, and overall building form.",
            13: "Trusses support the roof load and must be spaced correctly (1200mm metal, 600mm tile).",
            14: "Structural steel provides load paths that cannot be achieved with wall frames alone.",
            16: "Roof panels are manufactured units that must fit transport limits (2400mm x 6000mm max).",
            20: "Wall panels are the final frame units sent to site for assembly.",
            28: "Panel drawings provide fabrication details for manufacturing.",
            32: "CSV files drive the CNC machines and provide cut lists for production.",
        }
        return reasons.get(step_number, "This step is required for project completion.")
    
    def _get_module_for_step(self, step_number: int) -> str:
        """Get the Vertex BD module for a step."""
        modules = {
            3: "File Menu",
            4: "Settings",
            5: "File Menu / Reference Drawings",
            6: "Wall Tool",
            7: "Wall Tool",
            8: "Floor Tool",
            9: "Insert Window",
            10: "Insert Door",
            11: "Ceiling Tool",
            12: "Roof Generator",
            13: "Truss Tool",
            14: "Component / Profile",
            16: "Panel Break / Generate Panels",
            20: "Generate Parts",
            28: "Drawing Tab",
            32: "Export",
        }
        return modules.get(step_number, "Modeling")
    
    def _get_main_path(self, kb_step: VertexStep) -> str:
        """Get the main Vertex path for a step."""
        for action in kb_step.actions:
            if action.vertex_path:
                return action.vertex_path
        return ""
    
    def _get_substeps(self, kb_step: VertexStep) -> list[str]:
        """Get substeps from actions."""
        return [action.description for action in kb_step.actions]
    
    def _get_project_settings(self, step_number: int) -> dict[str, str]:
        """Get project-specific settings for a step."""
        settings = {}
        
        if step_number == 4:  # Project parameters
            if self.project.floors:
                settings["ground_floor_height"] = f"{int(self.project.floors[0].height)}mm"
            else:
                settings["ground_floor_height"] = "2700mm"
            settings["joinery_height"] = "2100mm"
        
        elif step_number == 6:  # Walls
            walls_by_type = {}
            for wall in self.project.walls:
                wall_type = wall.wall_type.value
                walls_by_type[wall_type] = walls_by_type.get(wall_type, 0) + 1
            settings.update({k: str(v) for k, v in walls_by_type.items()})
        
        elif step_number == 13:  # Trusses
            settings["thickness"] = "45mm"
            settings["spacing"] = "1200mm"  # Default metal
            settings["hip_drop"] = "90mm"
        
        return settings
    
    def _get_project_values(self, step_number: int) -> dict[str, str]:
        """Get project-specific values derived from analysis."""
        values = {}
        
        if step_number == 6:  # Walls
            values["external_count"] = str(self.project.summary.external_walls)
            values["internal_lb_count"] = str(self.project.summary.internal_lb_walls)
            values["internal_nlb_count"] = str(self.project.summary.internal_nlb_walls)
        
        elif step_number == 9:  # Windows
            values["window_count"] = str(self.project.summary.windows)
        
        elif step_number == 10:  # Doors
            values["door_count"] = str(self.project.summary.doors)
        
        return values
    
    def _get_substeps_for_step(self, step_number: int) -> list[str]:
        """Get detailed substeps for known steps."""
        substeps = {
            5: [
                "Go to File >> Open file and select the DWG",
                "File >> Save as >> Create 'ref' folder >> Save as .vxp",
                "Reference Drawing >> Open Reference Drawing or Model",
                "Select the .vxp file",
                "Move bottom left corner to reference point (Shift+A to confirm)",
                "Reference Drawings >> Select Layer >> Choose relevant layers",
            ],
            6: [
                "Check with builder for any special cladding requirements",
                "Select external wall type based on wall width, height, wind category",
                "Draw external walls clockwise from bottom-left corner",
                "Arrow must point to external side of house",
                "Lock direction: 'I' for vertical, 'U' for horizontal",
                "Select internal non-load-bearing walls from library",
                "Draw internal walls with arrow on side with more space",
                "Check connections: red circles = connected, blue = not",
                "Create T or corner connections as needed",
                "Verify all dimensions match architectural plans",
            ],
            13: [
                "Go to Roof Layout 2D",
                "Mark load-bearing walls with grey rectangle on layer 2",
                "Truss >> Trusses >> Set parameters",
                "Label Type: T, Panel: TRUSS, Spacing per roof type",
                "Select roof slopes (above) then ceiling (below)",
                "Select bearing wall range to generate trusses",
                "Check first truss is 1200-1800mm from external wall",
                "Shuffle trusses around manhole and AC return",
                "Apply 90mm hip drop to all trusses",
                "Check 3D for shallow or complex trusses",
            ],
        }
        return substeps.get(step_number, [])
