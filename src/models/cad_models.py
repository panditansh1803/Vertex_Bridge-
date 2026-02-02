"""
CAD Data Models

Core data structures for representing CAD elements, project analysis,
and validation results. All models are based on the Vertex BD detailing
manual specifications.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
from datetime import datetime


# =============================================================================
# GEOMETRY PRIMITIVES
# =============================================================================

@dataclass
class Point2D:
    """2D point in CAD coordinate space (mm)."""
    x: float
    y: float
    
    def distance_to(self, other: "Point2D") -> float:
        """Calculate distance to another point."""
        return ((self.x - other.x) ** 2 + (self.y - other.y) ** 2) ** 0.5
    
    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Point2D):
            return False
        return abs(self.x - other.x) < 1.0 and abs(self.y - other.y) < 1.0


@dataclass
class Point3D:
    """3D point in CAD coordinate space (mm)."""
    x: float
    y: float
    z: float
    
    def to_2d(self) -> Point2D:
        """Project to 2D (XY plane)."""
        return Point2D(self.x, self.y)


@dataclass
class BoundingBox:
    """Axis-aligned bounding box."""
    min_point: Point2D
    max_point: Point2D
    
    @property
    def width(self) -> float:
        return abs(self.max_point.x - self.min_point.x)
    
    @property
    def height(self) -> float:
        return abs(self.max_point.y - self.min_point.y)
    
    @property
    def center(self) -> Point2D:
        return Point2D(
            (self.min_point.x + self.max_point.x) / 2,
            (self.min_point.y + self.max_point.y) / 2
        )


# =============================================================================
# WALL MODELS
# =============================================================================

class WallType(Enum):
    """Wall classification types based on Vertex BD manual."""
    EXTERNAL = "external"
    INTERNAL_LOAD_BEARING = "internal_load_bearing"
    INTERNAL_NON_LOAD_BEARING = "internal_non_load_bearing"
    BULKHEAD = "bulkhead"
    BATH_FRAME = "bath_frame"
    WEBBED_BEAM = "webbed_beam"
    UNKNOWN = "unknown"


@dataclass
class Wall:
    """
    Wall element extracted from CAD.
    
    Based on Vertex BD Step 6: Generating walls
    - External/internal classification
    - Load-bearing status
    - Thickness (70mm, 89mm, 90mm, 140mm, 150mm)
    - Height derived from floor height + joinery
    """
    id: str
    start_point: Point2D
    end_point: Point2D
    thickness: float  # mm (70, 89, 90, 140, 150)
    height: float  # mm
    wall_type: WallType
    bmt: float  # Base Metal Thickness (0.55, 0.75, 0.95)
    layer: str  # Source CAD layer
    
    # Optional properties
    floor_level: int = 0  # 0 = Ground, 1 = First, etc.
    is_connected: bool = False
    connected_wall_ids: list[str] = field(default_factory=list)
    
    # Inferred properties
    roof_load_width: Optional[float] = None  # mm
    wind_category: Optional[str] = None
    
    @property
    def length(self) -> float:
        """Calculate wall length."""
        return self.start_point.distance_to(self.end_point)
    
    @property
    def is_horizontal(self) -> bool:
        """Check if wall is primarily horizontal."""
        dx = abs(self.end_point.x - self.start_point.x)
        dy = abs(self.end_point.y - self.start_point.y)
        return dx > dy
    
    @property
    def is_load_bearing(self) -> bool:
        """Check if wall is load-bearing."""
        return self.wall_type in [WallType.EXTERNAL, WallType.INTERNAL_LOAD_BEARING]
    
    @property
    def centerline(self) -> tuple[Point2D, Point2D]:
        """Get wall centerline."""
        return (self.start_point, self.end_point)


# =============================================================================
# OPENING MODELS
# =============================================================================

class OpeningType(Enum):
    """Opening classification types."""
    DOOR_EXTERNAL = "door_external"
    DOOR_INTERNAL = "door_internal"
    DOOR_GARAGE = "door_garage"
    WINDOW = "window"
    CAVITY_SLIDER_SINGLE = "cavity_slider_single"
    CAVITY_SLIDER_DOUBLE = "cavity_slider_double"
    NICHE = "niche"
    UNKNOWN = "unknown"


@dataclass
class Opening:
    """
    Door or window opening extracted from CAD.
    
    Based on Vertex BD Step 9-10: Inserting windows and doors
    - Standard sizes with clearances
    - Joinery heights (2100mm, 2400mm)
    - Clearances: +30mm header, +30mm sill, +53mm width, +60mm height
    """
    id: str
    opening_type: OpeningType
    width: float  # mm (actual opening size, including clearance)
    height: float  # mm (actual opening size, including clearance)
    sill_height: float  # mm from floor
    header_height: float  # mm from floor
    parent_wall_id: str
    
    # Position along parent wall (mm from wall start)
    position_along_wall: float = 0.0
    
    # Original dimensions (leaf size before clearances)
    leaf_width: Optional[float] = None
    leaf_height: Optional[float] = None
    
    # CAD source
    layer: str = ""
    block_name: Optional[str] = None
    
    @property
    def is_door(self) -> bool:
        return self.opening_type in [
            OpeningType.DOOR_EXTERNAL,
            OpeningType.DOOR_INTERNAL,
            OpeningType.DOOR_GARAGE,
        ]
    
    @property
    def is_window(self) -> bool:
        return self.opening_type == OpeningType.WINDOW
    
    @property
    def is_cavity_slider(self) -> bool:
        return self.opening_type in [
            OpeningType.CAVITY_SLIDER_SINGLE,
            OpeningType.CAVITY_SLIDER_DOUBLE,
        ]


# =============================================================================
# STRUCTURAL ELEMENT MODELS
# =============================================================================

class StructuralElementType(Enum):
    """Structural element types from Vertex BD Step 14."""
    POST_TELESCOPIC = "post_telescopic"
    POST_ADJUSTABLE = "post_adjustable"
    BEAM_PFC = "beam_pfc"
    BEAM_BOXED = "beam_boxed"
    COLUMN_SHS = "column_shs"
    GARAGE_PORTAL = "garage_portal"
    SHS_BRACING_PANEL = "shs_bracing_panel"
    BASE_PLATE = "base_plate"
    UNKNOWN = "unknown"


@dataclass
class StructuralElement:
    """
    Structural steel element.
    
    Based on Vertex BD Step 14: Inserting structural steel
    """
    id: str
    element_type: StructuralElementType
    position: Point3D
    
    # Dimensions
    length: float  # mm
    width: Optional[float] = None  # mm
    height: Optional[float] = None  # mm
    
    # Profile specification
    profile: Optional[str] = None  # e.g., "65x65 SHS", "180 PFC"
    
    # Connection info
    connected_to: list[str] = field(default_factory=list)
    
    # Base plate details (if applicable)
    base_plate_width: Optional[float] = None
    base_plate_length: Optional[float] = None


# =============================================================================
# TRUSS MODELS
# =============================================================================

class TrussType(Enum):
    """Truss classification from Vertex BD Step 13."""
    FULL = "full"
    TRUNCATED_FIRST = "truncated_first"
    TRUNCATED_SECOND = "truncated_second"
    TRUNCATED_THIRD = "truncated_third"
    UNKNOWN = "unknown"


@dataclass
class Truss:
    """
    Roof truss element.
    
    Based on Vertex BD Step 13: Inserting trusses
    - Standard thickness: 45mm (70mm, 90mm occasionally)
    - Spacing: 1200mm metal, 600mm tile
    - Max length: 12000mm
    - Hip drop: 90mm
    """
    id: str
    truss_type: TrussType
    span: float  # mm
    spacing: float  # mm (1200 or 600)
    pitch: float  # degrees
    
    # Position
    start_point: Point2D
    end_point: Point2D
    
    # Specifications
    thickness: int = 45  # mm
    hip_drop: int = 90  # mm
    
    # Labels
    label: str = ""  # e.g., "T1", "T2"
    
    # Bearing info
    bearing_wall_ids: list[str] = field(default_factory=list)
    
    @property
    def length(self) -> float:
        return self.start_point.distance_to(self.end_point)
    
    @property
    def needs_splitting(self) -> bool:
        """Check if truss exceeds 12m and needs cutting on loadbearing wall."""
        return self.length > 12000


# =============================================================================
# ROOF PANEL MODELS
# =============================================================================

@dataclass
class RoofPanel:
    """
    Roof panel element.
    
    Based on Vertex BD Step 16: Generating parts for Roof Panels
    - Max dimensions: 2400mm x 6000mm
    - Rafter spacing: 1200mm metal, 600mm tile
    """
    id: str
    width: float  # mm (max 2400)
    length: float  # mm (max 6000)
    pitch: float  # degrees
    
    # Position
    position: Point3D
    
    # Specifications
    rafter_spacing: int  # 600 or 1200 mm
    profile: str = "C89x41_0.75"
    
    # Panel type
    is_hip_corner: bool = False
    is_ridge: bool = False
    is_gable_end: bool = False
    
    @property
    def exceeds_size_limit(self) -> bool:
        return self.width > 2400 or self.length > 6000


# =============================================================================
# FLOOR MODELS
# =============================================================================

@dataclass
class Floor:
    """
    Floor/level definition.
    
    Based on Vertex BD Step 4-5: Project Parameters
    """
    level: int  # 0 = Ground, 1 = First, etc.
    name: str  # "Ground Floor", "First Floor", etc.
    height: float  # mm from datum
    ceiling_height: float  # mm (height of this floor's ceiling)
    
    # Slab info
    slab_thickness: Optional[float] = None
    has_setdown: bool = False
    setdown_areas: list[BoundingBox] = field(default_factory=list)


# =============================================================================
# VALIDATION MODELS
# =============================================================================

class WarningSeverity(Enum):
    """Validation warning severity levels."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class ValidationWarning:
    """
    Engineering validation warning.
    
    Based on Vertex BD manual rules and engineering best practices.
    """
    id: str
    severity: WarningSeverity
    category: str  # "span", "dimension", "conflict", "missing", etc.
    message: str
    
    # Location
    element_id: Optional[str] = None
    element_type: Optional[str] = None
    location: Optional[Point2D] = None
    
    # Resolution
    suggested_fix: Optional[str] = None
    vertex_action: Optional[str] = None  # Vertex BD action to fix


# =============================================================================
# PROJECT SUMMARY MODELS
# =============================================================================

@dataclass
class ProjectSummary:
    """High-level project summary after analysis."""
    
    # Element counts
    total_walls: int = 0
    external_walls: int = 0
    internal_lb_walls: int = 0
    internal_nlb_walls: int = 0
    
    total_openings: int = 0
    doors: int = 0
    windows: int = 0
    
    total_trusses: int = 0
    total_roof_panels: int = 0
    total_structural_elements: int = 0
    
    # Building info
    floor_count: int = 1
    total_floor_area: float = 0.0  # m²
    
    # Validation summary
    total_warnings: int = 0
    errors: int = 0
    critical_issues: int = 0


@dataclass
class ProjectAnalysis:
    """
    Complete project analysis result.
    
    This is the main output of the CAD analysis pipeline,
    containing all extracted elements and validation results.
    """
    project_id: str
    project_name: str
    created_at: datetime = field(default_factory=datetime.now)
    
    # Source files
    source_files: list[str] = field(default_factory=list)
    
    # Extracted elements
    floors: list[Floor] = field(default_factory=list)
    walls: list[Wall] = field(default_factory=list)
    openings: list[Opening] = field(default_factory=list)
    trusses: list[Truss] = field(default_factory=list)
    roof_panels: list[RoofPanel] = field(default_factory=list)
    structural_elements: list[StructuralElement] = field(default_factory=list)
    
    # Validation
    warnings: list[ValidationWarning] = field(default_factory=list)
    
    # Summary
    summary: ProjectSummary = field(default_factory=ProjectSummary)
    
    # Analysis state
    is_complete: bool = False
    completion_percentage: float = 0.0
    
    def get_wall_by_id(self, wall_id: str) -> Optional[Wall]:
        """Get wall by ID."""
        for wall in self.walls:
            if wall.id == wall_id:
                return wall
        return None
    
    def get_walls_by_type(self, wall_type: WallType) -> list[Wall]:
        """Get all walls of a specific type."""
        return [w for w in self.walls if w.wall_type == wall_type]
    
    def get_openings_for_wall(self, wall_id: str) -> list[Opening]:
        """Get all openings in a specific wall."""
        return [o for o in self.openings if o.parent_wall_id == wall_id]
    
    def get_warnings_by_severity(self, severity: WarningSeverity) -> list[ValidationWarning]:
        """Get all warnings of a specific severity."""
        return [w for w in self.warnings if w.severity == severity]
    
    def update_summary(self) -> None:
        """Recalculate project summary from current elements."""
        self.summary = ProjectSummary(
            total_walls=len(self.walls),
            external_walls=len([w for w in self.walls if w.wall_type == WallType.EXTERNAL]),
            internal_lb_walls=len([w for w in self.walls if w.wall_type == WallType.INTERNAL_LOAD_BEARING]),
            internal_nlb_walls=len([w for w in self.walls if w.wall_type == WallType.INTERNAL_NON_LOAD_BEARING]),
            total_openings=len(self.openings),
            doors=len([o for o in self.openings if o.is_door]),
            windows=len([o for o in self.openings if o.is_window]),
            total_trusses=len(self.trusses),
            total_roof_panels=len(self.roof_panels),
            total_structural_elements=len(self.structural_elements),
            floor_count=len(self.floors) if self.floors else 1,
            total_warnings=len(self.warnings),
            errors=len([w for w in self.warnings if w.severity == WarningSeverity.ERROR]),
            critical_issues=len([w for w in self.warnings if w.severity == WarningSeverity.CRITICAL]),
        )
