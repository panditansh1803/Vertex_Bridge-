"""
Checklist Generator Module

Generates project-specific checklists based on CAD analysis and Vertex BD workflow.
"""

import logging
from dataclasses import dataclass, field
from typing import Optional
from enum import Enum

from ..models.cad_models import ProjectAnalysis, WallType
from .knowledge_processor import get_knowledge_base, VertexStep

logger = logging.getLogger(__name__)


class ChecklistStatus(Enum):
    """Status of a checklist item."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    SKIPPED = "skipped"
    BLOCKED = "blocked"


@dataclass
class ChecklistItem:
    """A single checklist item."""
    id: str
    step_number: int
    title: str
    description: str
    vertex_path: str
    
    # Status
    status: ChecklistStatus = ChecklistStatus.PENDING
    
    # Project-specific inputs
    inputs: dict[str, str] = field(default_factory=dict)
    
    # Expected outcome
    expected_outcome: str = ""
    
    # Warnings and notes
    common_mistakes: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    
    # Dependencies
    depends_on: list[str] = field(default_factory=list)


@dataclass
class Checklist:
    """Complete project checklist."""
    project_id: str
    items: list[ChecklistItem] = field(default_factory=list)
    
    def get_by_id(self, item_id: str) -> Optional[ChecklistItem]:
        for item in self.items:
            if item.id == item_id:
                return item
        return None
    
    def get_pending(self) -> list[ChecklistItem]:
        return [i for i in self.items if i.status == ChecklistStatus.PENDING]
    
    def get_completed(self) -> list[ChecklistItem]:
        return [i for i in self.items if i.status == ChecklistStatus.COMPLETED]
    
    @property
    def progress_percent(self) -> float:
        if not self.items:
            return 0.0
        completed = len(self.get_completed())
        return (completed / len(self.items)) * 100


class ChecklistGenerator:
    """
    Generates project-specific checklists.
    
    Combines:
    - Vertex BD workflow steps
    - Project analysis results
    - Project-specific parameters
    
    Usage:
        generator = ChecklistGenerator(project_analysis)
        checklist = generator.generate()
        
        for item in checklist.get_pending():
            print(f"☐ {item.title}")
    """
    
    def __init__(self, project: ProjectAnalysis):
        self.project = project
        self.kb = get_knowledge_base()
    
    def generate(self) -> Checklist:
        """
        Generate a complete project checklist.
        
        Returns:
            Checklist with all items for this project
        """
        checklist = Checklist(project_id=self.project.project_id)
        
        # Phase 1: Setup
        checklist.items.extend(self._generate_setup_items())
        
        # Phase 2: Walls
        checklist.items.extend(self._generate_wall_items())
        
        # Phase 3: Openings
        checklist.items.extend(self._generate_opening_items())
        
        # Phase 4: Roof and Trusses
        checklist.items.extend(self._generate_roof_items())
        
        # Phase 5: Structural Steel
        checklist.items.extend(self._generate_structural_items())
        
        # Phase 6: Panels
        checklist.items.extend(self._generate_panel_items())
        
        # Phase 7: Finalization
        checklist.items.extend(self._generate_finalization_items())
        
        logger.info(f"Generated checklist with {len(checklist.items)} items")
        return checklist
    
    def _generate_setup_items(self) -> list[ChecklistItem]:
        """Generate setup phase items."""
        items = []
        
        # Step 3: Create new job
        items.append(ChecklistItem(
            id="setup_create_job",
            step_number=3,
            title="Create new job in Vertex BD",
            description="Set up a new project with job number and address",
            vertex_path="File >> New",
            inputs={
                "project_id": self.project.project_id,
                "project_name": self.project.project_name,
            },
            expected_outcome="New project created with correct ID and name",
        ))
        
        # Step 4: Project Parameters
        floor_height = 2700  # Default, would come from analysis
        if self.project.floors:
            floor_height = int(self.project.floors[0].height)
        
        items.append(ChecklistItem(
            id="setup_project_params",
            step_number=4,
            title="Set Project Parameters",
            description="Configure ground floor height and joinery height",
            vertex_path="Settings >> Design Settings >> Project Parameters",
            inputs={
                "ground_floor_height": f"{floor_height}mm",
                "joinery_height": "2100mm",
            },
            expected_outcome="Heights configured for wall generation",
            depends_on=["setup_create_job"],
        ))
        
        # Step 5: Import DWG
        items.append(ChecklistItem(
            id="setup_import_dwg",
            step_number=5,
            title="Import DWG background",
            description="Import architectural DWG as reference drawing",
            vertex_path="File >> Open file >> Reference Drawings >> Open Reference",
            inputs={
                "source_file": self.project.source_files[0] if self.project.source_files else "architectural.dwg",
            },
            expected_outcome="DWG visible as reference background",
            common_mistakes=[
                "Not moving DWG to reference point (bottom left corner)",
                "Not saving as .vxp before setting as reference",
            ],
            depends_on=["setup_project_params"],
        ))
        
        return items
    
    def _generate_wall_items(self) -> list[ChecklistItem]:
        """Generate wall-related checklist items."""
        items = []
        summary = self.project.summary
        
        # External walls
        if summary.external_walls > 0:
            items.append(ChecklistItem(
                id="walls_external",
                step_number=6,
                title=f"Generate external walls ({summary.external_walls} walls)",
                description="Draw external walls clockwise, arrow pointing outward",
                vertex_path="Wall >> SF 70x35mm Walls >> External Wall (select by specs)",
                inputs={
                    "wall_count": str(summary.external_walls),
                    "direction": "Clockwise from bottom-left",
                },
                expected_outcome="All external walls drawn with correct connections",
                common_mistakes=[
                    "Arrow pointing wrong direction (should face outside)",
                    "Not pressing 'I' (vertical) or 'U' (horizontal) to lock direction",
                ],
                depends_on=["setup_import_dwg"],
            ))
        
        # Internal load-bearing walls
        if summary.internal_lb_walls > 0:
            items.append(ChecklistItem(
                id="walls_internal_lb",
                step_number=6,
                title=f"Generate internal load-bearing walls ({summary.internal_lb_walls} walls)",
                description="Draw internal LB walls as defined by engineer",
                vertex_path="Wall >> SF 70x35mm Walls >> Internal LB Wall",
                inputs={
                    "wall_count": str(summary.internal_lb_walls),
                },
                expected_outcome="All internal LB walls placed per engineering markup",
                notes=["LB walls defined by engineer - verify locations"],
                depends_on=["walls_external"],
            ))
        
        # Internal non-load-bearing walls
        if summary.internal_nlb_walls > 0:
            items.append(ChecklistItem(
                id="walls_internal_nlb",
                step_number=6,
                title=f"Generate internal non-load-bearing walls ({summary.internal_nlb_walls} walls)",
                description="Draw internal partition walls",
                vertex_path="Wall >> SF 70x35mm Walls >> Internal NLB Wall",
                inputs={
                    "wall_count": str(summary.internal_nlb_walls),
                    "height_adjustment": "-30mm from ceiling (battens) or -15mm (ICJ)",
                },
                expected_outcome="All partition walls drawn with labels on clear side",
                depends_on=["walls_internal_lb"] if summary.internal_lb_walls > 0 else ["walls_external"],
            ))
        
        # Wall connections check
        items.append(ChecklistItem(
            id="walls_connections",
            step_number=6,
            title="Check all wall connections",
            description="Verify all walls are properly connected (red circles)",
            vertex_path="Select wall >> View edge colors (red=connected, blue=not)",
            expected_outcome="All wall edges show red (connected)",
            common_mistakes=[
                "Missing T-connections at wall intersections",
                "Missing corner connections",
            ],
            depends_on=["walls_internal_nlb"] if summary.internal_nlb_walls > 0 else ["walls_external"],
        ))
        
        return items
    
    def _generate_opening_items(self) -> list[ChecklistItem]:
        """Generate opening-related checklist items."""
        items = []
        summary = self.project.summary
        
        # Windows
        if summary.windows > 0:
            items.append(ChecklistItem(
                id="openings_windows",
                step_number=9,
                title=f"Insert window openings ({summary.windows} windows)",
                description="Add window openings with correct sizes and joinery heights",
                vertex_path="Insert Window >> Exterior Opening >> Custom",
                inputs={
                    "window_count": str(summary.windows),
                    "standard_header": "2130mm (2100 joinery + 30mm)",
                },
                expected_outcome="All windows inserted with correct clearances",
                notes=[
                    "Kitchen bench windows: sill at 870mm (900mm bench - 30mm)",
                    "+30mm header clearance, +30mm sill clearance",
                ],
                depends_on=["walls_connections"],
            ))
        
        # Doors
        if summary.doors > 0:
            items.append(ChecklistItem(
                id="openings_doors",
                step_number=10,
                title=f"Insert door openings ({summary.doors} doors)",
                description="Add door openings with standard clearances",
                vertex_path="Insert Door >> 01.sfp basic Openings",
                inputs={
                    "door_count": str(summary.doors),
                    "clearance": "+53mm width, +60mm height",
                },
                expected_outcome="All doors inserted at correct positions",
                common_mistakes=[
                    "Door too close to wall corner (minimum 35mm)",
                    "Using wrong opening size for door leaf",
                ],
                depends_on=["openings_windows"] if summary.windows > 0 else ["walls_connections"],
            ))
        
        return items
    
    def _generate_roof_items(self) -> list[ChecklistItem]:
        """Generate roof and truss checklist items."""
        items = []
        
        # Ceiling
        items.append(ChecklistItem(
            id="roof_ceiling",
            step_number=11,
            title="Insert ceiling",
            description="Create ceiling to define truss envelope",
            vertex_path="F4 >> Ground Floor Ceiling >> Ceiling >> SF-70x35x0.75mm",
            expected_outcome="Ceiling shaped on external walls including porch/alfresco",
            notes=["Include porch, alfresco, balconies in ceiling"],
            depends_on=["openings_doors"],
        ))
        
        # Roof
        items.append(ChecklistItem(
            id="roof_generate",
            step_number=12,
            title="Generate roof",
            description="Create roof from eave lines",
            vertex_path="Roof >> Roof Generator",
            inputs={
                "material": "ROOF_C89x41_0.75",
                "fascia_height": "200mm",
            },
            expected_outcome="Roof generated with correct pitch and eaves",
            notes=[
                "Pick largest eave overhang first, adjust others after",
                "Hips and valleys should pass through wall corners",
            ],
            depends_on=["roof_ceiling"],
        ))
        
        # Trusses
        if self.project.summary.total_trusses > 0 or True:  # Always include
            items.append(ChecklistItem(
                id="roof_trusses",
                step_number=13,
                title="Generate roof trusses",
                description="Insert trusses with correct spacing and direction",
                vertex_path="Roof Layout >> Truss >> Trusses",
                inputs={
                    "thickness": "45mm",
                    "spacing": "1200mm (metal) or 600mm (tile)",
                    "offset_first": "Same as spacing",
                },
                expected_outcome="Trusses generated with correct spacing from walls",
                common_mistakes=[
                    "First truncated truss not 1200-1800mm from external wall",
                    "Trusses blocking manhole or AC return",
                    "Truss over 12m not split on LB wall",
                ],
                depends_on=["roof_generate"],
            ))
        
        return items
    
    def _generate_structural_items(self) -> list[ChecklistItem]:
        """Generate structural steel checklist items."""
        items = []
        
        if self.project.summary.total_structural_elements > 0:
            items.append(ChecklistItem(
                id="structural_steel",
                step_number=14,
                title=f"Insert structural steel ({self.project.summary.total_structural_elements} elements)",
                description="Add beams, posts, and connections per engineer markup",
                vertex_path="Modeling >> Component >> SCF >> Standard Structural Steel",
                expected_outcome="All structural steel placed per engineer specs",
                notes=[
                    "Telescopic posts: covered by brickwork, extendable on site",
                    "Adjustable posts: send 500mm longer than modeled height",
                ],
                depends_on=["roof_trusses"],
            ))
        
        return items
    
    def _generate_panel_items(self) -> list[ChecklistItem]:
        """Generate panel generation checklist items."""
        items = []
        
        # Roof panels
        items.append(ChecklistItem(
            id="panels_roof",
            step_number=16,
            title="Generate roof panels",
            description="Create roof panels on slopes perpendicular to trusses",
            vertex_path="Roof Layout >> Panel Break >> Generate Panels",
            inputs={
                "max_width": "2400mm",
                "max_length": "6000mm",
            },
            expected_outcome="Roof panels generated within size limits",
            notes=[
                "Hip corners need panels on both sides",
                "Middle panels over size can be flat-packed (delete noggin)",
            ],
            depends_on=["roof_trusses"],
        ))
        
        # Wall panels
        items.append(ChecklistItem(
            id="panels_walls",
            step_number=20,
            title="Generate wall panels",
            description="Generate parts for all wall frames",
            vertex_path="Select walls >> Right click >> Generate Parts",
            expected_outcome="All wall panels generated with correct studs and noggins",
            depends_on=["panels_roof"],
        ))
        
        return items
    
    def _generate_finalization_items(self) -> list[ChecklistItem]:
        """Generate finalization checklist items."""
        items = []
        
        # Collision check
        items.append(ChecklistItem(
            id="final_collision",
            step_number=27,
            title="Check collisions",
            description="Verify no clashes between steel, trusses, panels",
            vertex_path="3D View >> Visual inspection",
            expected_outcome="No collisions between elements",
            depends_on=["panels_walls"],
        ))
        
        # Panel drawings
        items.append(ChecklistItem(
            id="final_drawings",
            step_number=28,
            title="Generate panel drawings",
            description="Create drawings for all panels",
            vertex_path="Select panels >> Open Drawing >> Create Panel Drawing",
            expected_outcome="All panel drawings generated",
            depends_on=["final_collision"],
        ))
        
        # CSV export
        items.append(ChecklistItem(
            id="final_csv",
            step_number=32,
            title="Generate CSV files",
            description="Export data for manufacturing",
            vertex_path="File >> Export >> CSV",
            expected_outcome="CSV files ready for production",
            depends_on=["final_drawings"],
        ))
        
        return items
