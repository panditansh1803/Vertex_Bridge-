"""
Structural Analyzer Module

Analyzes structural elements including beams, columns, trusses,
and load paths according to Vertex BD requirements.
"""

import logging
from typing import Optional
from dataclasses import dataclass, field

from ..models.cad_models import (
    Wall, WallType, Truss, TrussType, StructuralElement, 
    StructuralElementType, Point2D, BoundingBox
)
from ..config import get_config

logger = logging.getLogger(__name__)


@dataclass
class SpanAnalysis:
    """Analysis of a span between supports."""
    start_wall_id: str
    end_wall_id: str
    span_length: float  # mm
    is_within_limit: bool
    needs_intermediate_support: bool
    suggested_support_location: Optional[Point2D] = None


@dataclass
class TrussAnalysis:
    """Truss configuration analysis."""
    direction: str  # "horizontal" or "vertical" (relative to building)
    spacing: int  # 600 or 1200 mm
    estimated_count: int
    max_span: float
    needs_splitting: bool
    notes: list[str] = field(default_factory=list)


@dataclass
class StructuralAnalysisResult:
    """Complete structural analysis result."""
    spans: list[SpanAnalysis]
    truss_analysis: Optional[TrussAnalysis]
    structural_elements: list[StructuralElement]
    warnings: list[str]


class StructuralAnalyzer:
    """
    Analyzes structural requirements based on Vertex BD manual.
    
    Key Rules from Vertex Guide:
    - Max span without internal LB wall: 6.2m (6200mm)
    - Max truss length: 12m (12000mm) - must split on LB wall
    - Truss spacing: 1200mm (metal roof), 600mm (tile roof)
    - First truncated truss: 1200-1800mm from external wall
    
    Usage:
        analyzer = StructuralAnalyzer(walls, building_envelope)
        result = analyzer.analyze()
    """
    
    def __init__(
        self,
        walls: list[Wall],
        building_envelope: Optional[BoundingBox] = None,
        roof_type: str = "metal",  # "metal" or "tile"
    ):
        self.walls = walls
        self.envelope = building_envelope
        self.roof_type = roof_type
        self.config = get_config()
    
    def analyze(self) -> StructuralAnalysisResult:
        """
        Perform complete structural analysis.
        
        Returns:
            StructuralAnalysisResult with all findings
        """
        warnings = []
        
        # Analyze spans
        spans = self._analyze_spans()
        
        # Check for over-spanned areas
        for span in spans:
            if not span.is_within_limit:
                warnings.append(
                    f"Span of {span.span_length:.0f}mm exceeds limit of 6200mm - "
                    f"needs intermediate load-bearing wall"
                )
        
        # Analyze truss configuration
        truss_analysis = self._analyze_truss_configuration()
        
        if truss_analysis and truss_analysis.needs_splitting:
            warnings.append(
                f"Max truss span of {truss_analysis.max_span:.0f}mm exceeds 12000mm - "
                f"trusses must be split on load-bearing wall"
            )
        
        # Identify structural elements needed
        structural_elements = self._identify_structural_needs(spans)
        
        return StructuralAnalysisResult(
            spans=spans,
            truss_analysis=truss_analysis,
            structural_elements=structural_elements,
            warnings=warnings,
        )
    
    def get_load_bearing_walls(self) -> list[Wall]:
        """Get all load-bearing walls."""
        return [
            w for w in self.walls 
            if w.wall_type in [WallType.EXTERNAL, WallType.INTERNAL_LOAD_BEARING]
        ]
    
    def calculate_roof_load_width(self, wall: Wall) -> float:
        """
        Calculate the roof load width for a wall.
        
        Roof load width is the tributary width of roof the wall supports.
        Generally half the span to the next parallel wall.
        """
        if not self.envelope:
            return 3000  # Default assumption
        
        if wall.is_horizontal:
            # Horizontal wall - load comes from above/below
            half_depth = self.envelope.height / 2
            return half_depth
        else:
            # Vertical wall - load comes from sides
            half_width = self.envelope.width / 2
            return half_width
    
    def _analyze_spans(self) -> list[SpanAnalysis]:
        """Analyze spans between load-bearing walls."""
        spans = []
        lb_walls = self.get_load_bearing_walls()
        
        if not lb_walls:
            return spans
        
        max_span = self.config.vertex_bd.max_span_without_lb
        
        # Group walls by orientation
        horizontal_walls = [w for w in lb_walls if w.is_horizontal]
        vertical_walls = [w for w in lb_walls if not w.is_horizontal]
        
        # Analyze vertical spans (between horizontal walls)
        spans.extend(self._analyze_wall_group_spans(horizontal_walls, "y", max_span))
        
        # Analyze horizontal spans (between vertical walls)
        spans.extend(self._analyze_wall_group_spans(vertical_walls, "x", max_span))
        
        return spans
    
    def _analyze_wall_group_spans(
        self, 
        walls: list[Wall], 
        axis: str,
        max_span: float
    ) -> list[SpanAnalysis]:
        """Analyze spans between a group of parallel walls."""
        spans = []
        
        if len(walls) < 2:
            return spans
        
        # Sort walls by position on axis
        if axis == "x":
            sorted_walls = sorted(walls, key=lambda w: w.start_point.x)
        else:
            sorted_walls = sorted(walls, key=lambda w: w.start_point.y)
        
        # Check spans between consecutive walls
        for i in range(len(sorted_walls) - 1):
            wall1 = sorted_walls[i]
            wall2 = sorted_walls[i + 1]
            
            if axis == "x":
                span_length = abs(wall2.start_point.x - wall1.start_point.x)
            else:
                span_length = abs(wall2.start_point.y - wall1.start_point.y)
            
            is_within_limit = span_length <= max_span
            needs_support = span_length > max_span
            
            suggested_location = None
            if needs_support:
                # Suggest midpoint
                if axis == "x":
                    mid_x = (wall1.start_point.x + wall2.start_point.x) / 2
                    mid_y = (wall1.start_point.y + wall2.start_point.y) / 2
                else:
                    mid_x = (wall1.start_point.x + wall2.start_point.x) / 2
                    mid_y = (wall1.start_point.y + wall2.start_point.y) / 2
                suggested_location = Point2D(mid_x, mid_y)
            
            spans.append(SpanAnalysis(
                start_wall_id=wall1.id,
                end_wall_id=wall2.id,
                span_length=span_length,
                is_within_limit=is_within_limit,
                needs_intermediate_support=needs_support,
                suggested_support_location=suggested_location,
            ))
        
        return spans
    
    def _analyze_truss_configuration(self) -> Optional[TrussAnalysis]:
        """Analyze optimal truss configuration."""
        if not self.envelope:
            return None
        
        # Determine truss direction (typically spans short direction)
        building_width = self.envelope.width
        building_depth = self.envelope.height
        
        if building_width >= building_depth:
            # Trusses run across width (horizontal)
            direction = "horizontal"
            span = building_width
            run_length = building_depth
        else:
            # Trusses run across depth (vertical)
            direction = "vertical"
            span = building_depth
            run_length = building_width
        
        # Determine spacing
        spacing = (
            self.config.vertex_bd.truss_spacing_tile 
            if self.roof_type == "tile" 
            else self.config.vertex_bd.truss_spacing_metal
        )
        
        # Estimate truss count
        estimated_count = int(run_length / spacing) + 1
        
        # Check if trusses need splitting
        max_truss_length = self.config.vertex_bd.max_truss_length
        needs_splitting = span > max_truss_length
        
        notes = []
        if needs_splitting:
            notes.append(
                f"Span of {span:.0f}mm exceeds {max_truss_length}mm - "
                f"split trusses on load-bearing wall, offset by 45mm"
            )
        
        if self.roof_type == "tile":
            notes.append("Tile roof - using 600mm truss spacing")
        else:
            notes.append("Metal roof - using 1200mm truss spacing")
        
        return TrussAnalysis(
            direction=direction,
            spacing=spacing,
            estimated_count=estimated_count,
            max_span=span,
            needs_splitting=needs_splitting,
            notes=notes,
        )
    
    def _identify_structural_needs(
        self, 
        spans: list[SpanAnalysis]
    ) -> list[StructuralElement]:
        """Identify structural elements needed based on analysis."""
        elements = []
        
        # For now, identify beams needed for long spans
        for span in spans:
            if span.needs_intermediate_support and span.suggested_support_location:
                # Suggest a beam at this location
                elements.append(StructuralElement(
                    id=f"beam_{span.start_wall_id}_{span.end_wall_id}",
                    element_type=StructuralElementType.BEAM_PFC,
                    position=Point2D(
                        span.suggested_support_location.x,
                        span.suggested_support_location.y
                    ).__dict__,  # Convert to dict for Point3D
                    length=span.span_length,
                    profile="180 PFC",  # Standard beam size
                ))
        
        return elements


def calculate_truss_edge_distance(
    wall_position: float,
    truss_spacing: int = 1200,
) -> float:
    """
    Calculate proper first truss distance from wall.
    
    From Vertex Guide Step 13:
    - First truncated truss: 1200-1800mm from external wall
    - Trusses supporting their own roof: edge can be up to 1800mm
    
    Args:
        wall_position: Position of external wall
        truss_spacing: Truss spacing (600 or 1200mm)
        
    Returns:
        Proper first truss position
    """
    # First truss should be at spacing distance
    # Can be adjusted to 1200-1800mm range
    min_distance = truss_spacing
    max_distance = 1800
    
    # Default to spacing
    return min_distance
