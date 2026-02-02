"""
Wall Classifier Module

Classifies walls as external, internal load-bearing, or non-load-bearing
based on geometric position, thickness, and structural analysis.
"""

import logging
from typing import Optional
from dataclasses import dataclass

from ..models.cad_models import Wall, WallType, Point2D, BoundingBox
from ..config import get_config

logger = logging.getLogger(__name__)


@dataclass
class WallClassification:
    """Result of wall classification with reasoning."""
    wall_id: str
    wall_type: WallType
    bmt: float
    confidence: float
    reasoning: str


class WallClassifier:
    """
    Classifies walls according to Vertex BD requirements.
    
    Based on Vertex BD Step 6: Generating walls
    
    Classification Rules:
    - External walls: Form the building envelope, min 0.75 BMT
    - Internal load-bearing: Support roof/floor loads, min 0.75 BMT
    - Internal non-load-bearing: Partition walls, min 0.55 BMT
    
    BMT Selection (from Vertex Guide):
    - Light loads, short spans: 0.55 BMT
    - Standard loads: 0.75 BMT  
    - Heavy loads, long spans: 0.95 BMT
    
    Usage:
        classifier = WallClassifier(walls, building_envelope)
        classified = classifier.classify_all()
    """
    
    def __init__(
        self, 
        walls: list[Wall],
        building_envelope: Optional[BoundingBox] = None,
    ):
        self.walls = walls
        self.config = get_config()
        
        # Calculate building envelope if not provided
        if building_envelope:
            self.envelope = building_envelope
        else:
            self.envelope = self._calculate_envelope()
        
        # Classification results
        self._classifications: dict[str, WallClassification] = {}
    
    def classify_all(self) -> list[WallClassification]:
        """
        Classify all walls.
        
        Returns:
            List of WallClassification results
        """
        self._classifications.clear()
        
        for wall in self.walls:
            classification = self._classify_wall(wall)
            self._classifications[wall.id] = classification
            
            # Update wall object
            wall.wall_type = classification.wall_type
            wall.bmt = classification.bmt
        
        return list(self._classifications.values())
    
    def classify_wall(self, wall: Wall) -> WallClassification:
        """Classify a single wall."""
        if wall.id in self._classifications:
            return self._classifications[wall.id]
        return self._classify_wall(wall)
    
    def get_walls_by_type(self, wall_type: WallType) -> list[Wall]:
        """Get all walls of a specific type after classification."""
        return [w for w in self.walls if w.wall_type == wall_type]
    
    def _classify_wall(self, wall: Wall) -> WallClassification:
        """
        Classify a wall based on geometric and structural analysis.
        
        Decision tree:
        1. Is wall on building envelope? → External
        2. Is wall supporting significant span? → Load-bearing
        3. Otherwise → Non-load-bearing
        """
        # Check if external
        is_external = self._is_on_envelope(wall)
        
        if is_external:
            return WallClassification(
                wall_id=wall.id,
                wall_type=WallType.EXTERNAL,
                bmt=0.75,
                confidence=0.9,
                reasoning="Wall is on building envelope boundary"
            )
        
        # Check if likely load-bearing
        is_load_bearing, lb_reason = self._is_likely_load_bearing(wall)
        
        if is_load_bearing:
            return WallClassification(
                wall_id=wall.id,
                wall_type=WallType.INTERNAL_LOAD_BEARING,
                bmt=0.75,
                confidence=0.7,
                reasoning=lb_reason
            )
        
        # Check for special wall types
        special_type = self._check_special_type(wall)
        if special_type:
            return special_type
        
        # Default to non-load-bearing
        return WallClassification(
            wall_id=wall.id,
            wall_type=WallType.INTERNAL_NON_LOAD_BEARING,
            bmt=0.55,
            confidence=0.8,
            reasoning="Internal wall with no load-bearing indicators"
        )
    
    def _is_on_envelope(self, wall: Wall) -> bool:
        """
        Check if wall is on building envelope.
        
        A wall is on the envelope if it lies along the
        bounding box edges (within tolerance).
        """
        if not self.envelope:
            return False
        
        tolerance = 100  # 100mm tolerance
        
        # Check if wall aligned with envelope edges
        mid_x = (wall.start_point.x + wall.end_point.x) / 2
        mid_y = (wall.start_point.y + wall.end_point.y) / 2
        
        # Left edge
        if abs(mid_x - self.envelope.min_point.x) < tolerance:
            if wall.is_horizontal is False:  # Vertical wall on left
                return True
        
        # Right edge
        if abs(mid_x - self.envelope.max_point.x) < tolerance:
            if wall.is_horizontal is False:
                return True
        
        # Bottom edge
        if abs(mid_y - self.envelope.min_point.y) < tolerance:
            if wall.is_horizontal:
                return True
        
        # Top edge
        if abs(mid_y - self.envelope.max_point.y) < tolerance:
            if wall.is_horizontal:
                return True
        
        return False
    
    def _is_likely_load_bearing(self, wall: Wall) -> tuple[bool, str]:
        """
        Determine if a wall is likely load-bearing.
        
        Heuristics based on Vertex Guide:
        1. Walls running perpendicular to expected truss direction
        2. Walls that would create spans if removed
        3. Thick walls (140mm, 150mm are often LB)
        4. Walls at regular spacing (structural grid)
        
        Note: Final LB determination should come from engineer.
        """
        reasons = []
        
        # Thick walls are more likely load-bearing
        if wall.thickness >= 140:
            reasons.append(f"Wall thickness ({wall.thickness}mm) suggests load-bearing")
        
        # Walls running in one primary direction often support trusses
        # Trusses typically span the short direction
        if self.envelope:
            building_width = self.envelope.width
            building_height = self.envelope.height
            
            # If building is wider than deep, vertical walls may be LB
            if building_width > building_height:
                if not wall.is_horizontal:
                    reasons.append("Vertical wall in wide building may support trusses")
            else:
                if wall.is_horizontal:
                    reasons.append("Horizontal wall in deep building may support trusses")
        
        # Long walls are more likely to be structural
        if wall.length > 3000:  # > 3m
            reasons.append(f"Wall length ({wall.length:.0f}mm) suggests structural purpose")
        
        # If multiple indicators, likely load-bearing
        if len(reasons) >= 2:
            return True, "; ".join(reasons)
        
        return False, ""
    
    def _check_special_type(self, wall: Wall) -> Optional[WallClassification]:
        """Check for special wall types like bulkheads or bath frames."""
        # Bulkheads typically have a bottom height > 0
        # This would be indicated by floor_level or special layer
        
        # Bath frames typically around 500-600mm high
        if wall.height < 700:
            return WallClassification(
                wall_id=wall.id,
                wall_type=WallType.BATH_FRAME,
                bmt=0.55,
                confidence=0.6,
                reasoning=f"Short wall height ({wall.height}mm) suggests bath frame"
            )
        
        return None
    
    def _calculate_envelope(self) -> Optional[BoundingBox]:
        """Calculate building envelope from all walls."""
        if not self.walls:
            return None
        
        all_x = []
        all_y = []
        
        for wall in self.walls:
            all_x.extend([wall.start_point.x, wall.end_point.x])
            all_y.extend([wall.start_point.y, wall.end_point.y])
        
        return BoundingBox(
            min_point=Point2D(min(all_x), min(all_y)),
            max_point=Point2D(max(all_x), max(all_y)),
        )


def infer_wall_height(
    wall: Wall,
    floor_height: float,
    joinery_height: float = 2100,
    uses_ceiling_battens: bool = True
) -> float:
    """
    Calculate wall height based on Vertex Guide formulas.
    
    From Vertex Guide Step 6:
    - LB walls: Ceiling Level (floor height)
    - NLB walls: Ceiling Level minus 15mm (ICJ) or 30mm (battens)
    - Minimum wall height: 2440mm
    
    Args:
        wall: Wall object
        floor_height: Ground floor height (mm)
        joinery_height: Joinery height (mm), typically 2100 or 2400
        uses_ceiling_battens: True for battens, False for ICJs
        
    Returns:
        Wall height in mm
    """
    base_height = floor_height
    
    # For non-load-bearing walls, subtract clearance
    if wall.wall_type == WallType.INTERNAL_NON_LOAD_BEARING:
        clearance = 30 if uses_ceiling_battens else 15
        base_height = floor_height - clearance
    
    # Enforce minimum wall height
    min_height = 2440
    
    return max(base_height, min_height)


def select_wall_profile(
    wall_type: WallType,
    thickness: int,
    roof_load_width: Optional[float] = None,
    wind_category: str = "N2",
    uses_icj: bool = False
) -> tuple[str, float]:
    """
    Select appropriate wall profile based on Vertex Guide specifications.
    
    Returns:
        Tuple of (profile_name, bmt)
    """
    # Profile naming convention from Vertex
    if wall_type == WallType.EXTERNAL:
        # External walls need higher BMT
        bmt = 0.75
        if roof_load_width and roof_load_width > 5000:
            bmt = 0.95
        profile = f"SF {thickness}x35mm, {bmt} LB"
        
    elif wall_type == WallType.INTERNAL_LOAD_BEARING:
        bmt = 0.75
        profile = f"SF {thickness}x35mm, {bmt} LB"
        
    else:  # Non-load-bearing
        bmt = 0.55
        profile = f"SF {thickness}x35mm, {bmt} NLB"
    
    return profile, bmt
