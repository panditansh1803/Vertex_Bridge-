"""
Opening Detector Module

Detects and classifies door and window openings, calculating
proper dimensions with clearances according to Vertex BD standards.
"""

import logging
from typing import Optional
from dataclasses import dataclass
from enum import Enum

from ..models.cad_models import Opening, OpeningType, Wall, Point2D
from ..config import get_config

logger = logging.getLogger(__name__)


class OpeningType(Enum):
    """Re-export for module interface."""
    DOOR_EXTERNAL = "door_external"
    DOOR_INTERNAL = "door_internal"
    DOOR_GARAGE = "door_garage"
    WINDOW = "window"
    CAVITY_SLIDER_SINGLE = "cavity_slider_single"
    CAVITY_SLIDER_DOUBLE = "cavity_slider_double"
    NICHE = "niche"
    UNKNOWN = "unknown"


# =============================================================================
# STANDARD OPENING SIZES (from Vertex Guide Step 9-10)
# =============================================================================

# Standard door leaf sizes (width x height in mm)
STANDARD_DOOR_LEAVES = [
    (620, 2040),
    (720, 2040),
    (820, 2040),
    (920, 2040),
    (620, 2340),
    (720, 2340),
    (820, 2340),
    (920, 2340),
]

# Door opening clearances
DOOR_WIDTH_CLEARANCE = 53  # mm added to width
DOOR_HEIGHT_CLEARANCE = 60  # mm added to height

# Calculate standard door openings
STANDARD_DOOR_OPENINGS = {
    (leaf_w, leaf_h): (leaf_w + DOOR_WIDTH_CLEARANCE, leaf_h + DOOR_HEIGHT_CLEARANCE)
    for leaf_w, leaf_h in STANDARD_DOOR_LEAVES
}

# Cavity slider calculations: Width = Leaf x 2 + 60mm
CAVITY_SLIDER_WIDTHS = {
    620: 1300,  # 620 x 2 + 60
    720: 1500,
    820: 1700,
    920: 1900,
}

# Double cavity slider: Width = Leaf x 4 + 80mm
DOUBLE_CAVITY_SLIDER_WIDTHS = {
    620: 2560,
    720: 2960,
    820: 3360,
    920: 3760,
}

# Standard header heights (joinery heights + clearance)
STANDARD_HEADER_HEIGHTS = [2130, 2430]  # 2100 + 30, 2400 + 30


@dataclass
class OpeningDetection:
    """Result of opening detection with derived values."""
    opening: Opening
    leaf_width: float
    leaf_height: float
    frame_opening_width: float
    frame_opening_height: float
    is_standard_size: bool
    notes: list[str]


class OpeningDetector:
    """
    Detects and classifies openings according to Vertex BD standards.
    
    Based on Vertex BD Step 9-10: Inserting windows and doors
    
    Key Rules:
    - Door openings: Width + 53mm, Height + 60mm
    - Window openings: +30mm header, +30mm sill
    - Cavity sliders: Width x 2 + 60mm (single) or Width x 4 + 80mm (double)
    - Garage doors: Confirm with builder, common 2130x4860mm
    
    Usage:
        detector = OpeningDetector(openings, walls)
        detected = detector.detect_all()
    """
    
    def __init__(
        self, 
        openings: list[Opening],
        walls: list[Wall],
    ):
        self.openings = openings
        self.walls = walls
        self.config = get_config()
        
        # Build wall lookup
        self._walls_by_id = {w.id: w for w in walls}
    
    def detect_all(self) -> list[OpeningDetection]:
        """
        Process all openings and calculate proper dimensions.
        
        Returns:
            List of OpeningDetection results
        """
        results = []
        
        for opening in self.openings:
            detection = self._process_opening(opening)
            results.append(detection)
            
            # Assign opening to nearest wall if not assigned
            if not opening.parent_wall_id:
                nearest_wall = self._find_nearest_wall(opening)
                if nearest_wall:
                    opening.parent_wall_id = nearest_wall.id
        
        return results
    
    def calculate_opening_dimensions(
        self,
        leaf_width: float,
        leaf_height: float,
        opening_type: OpeningType,
    ) -> tuple[float, float]:
        """
        Calculate frame opening dimensions from leaf size.
        
        Args:
            leaf_width: Door/window leaf width (mm)
            leaf_height: Door/window leaf height (mm)
            opening_type: Type of opening
            
        Returns:
            Tuple of (frame_width, frame_height)
        """
        if opening_type in [OpeningType.DOOR_INTERNAL, OpeningType.DOOR_EXTERNAL]:
            return (
                leaf_width + DOOR_WIDTH_CLEARANCE,
                leaf_height + DOOR_HEIGHT_CLEARANCE,
            )
        
        elif opening_type == OpeningType.CAVITY_SLIDER_SINGLE:
            # Width x 2 + 60
            return (
                leaf_width * 2 + 60,
                leaf_height + 30,  # Standard height clearance
            )
        
        elif opening_type == OpeningType.CAVITY_SLIDER_DOUBLE:
            # Width x 4 + 80
            return (
                leaf_width * 4 + 80,
                leaf_height + 30,
            )
        
        elif opening_type == OpeningType.WINDOW:
            # Windows typically need +30mm each side
            return (
                leaf_width + 60,
                leaf_height + 60,
            )
        
        # Default: no additional clearance
        return (leaf_width, leaf_height)
    
    def _process_opening(self, opening: Opening) -> OpeningDetection:
        """Process a single opening and calculate derived values."""
        notes = []
        
        # Determine if this is a standard size
        is_standard = False
        
        if opening.is_door:
            # Check against standard door openings
            for (leaf_w, leaf_h), (frame_w, frame_h) in STANDARD_DOOR_OPENINGS.items():
                if (abs(opening.width - frame_w) < 5 and 
                    abs(opening.height - frame_h) < 5):
                    is_standard = True
                    opening.leaf_width = leaf_w
                    opening.leaf_height = leaf_h
                    break
            
            if not is_standard:
                notes.append("Non-standard door size - verify with builder")
                # Infer leaf size from frame size
                opening.leaf_width = opening.width - DOOR_WIDTH_CLEARANCE
                opening.leaf_height = opening.height - DOOR_HEIGHT_CLEARANCE
        
        elif opening.is_window:
            # Windows have more varied sizes
            # Standard clearance is 30mm header and sill
            opening.leaf_width = opening.width - 60
            opening.leaf_height = opening.height - 60
            
            # Check for kitchen bench windows (sill around 870mm)
            if 850 <= opening.sill_height <= 950:
                notes.append("Kitchen bench window - verify 30mm sill clearance")
        
        elif opening.is_cavity_slider:
            # Calculate leaf size from frame opening
            if opening.opening_type == OpeningType.CAVITY_SLIDER_SINGLE:
                opening.leaf_width = (opening.width - 60) / 2
            else:  # Double
                opening.leaf_width = (opening.width - 80) / 4
            opening.leaf_height = opening.height - 30
        
        # Check header height
        if opening.header_height not in STANDARD_HEADER_HEIGHTS:
            notes.append(
                f"Non-standard header height {opening.header_height}mm - "
                f"standard is {STANDARD_HEADER_HEIGHTS}"
            )
        
        return OpeningDetection(
            opening=opening,
            leaf_width=opening.leaf_width or 0,
            leaf_height=opening.leaf_height or 0,
            frame_opening_width=opening.width,
            frame_opening_height=opening.height,
            is_standard_size=is_standard,
            notes=notes,
        )
    
    def _find_nearest_wall(self, opening: Opening) -> Optional[Wall]:
        """Find the wall that contains this opening."""
        # Use block position from opening
        if hasattr(opening, '_position'):
            pos = opening._position
        else:
            # No position info available
            return None
        
        min_distance = float('inf')
        nearest_wall = None
        
        for wall in self.walls:
            dist = self._point_to_line_distance(
                pos, 
                wall.start_point, 
                wall.end_point
            )
            if dist < min_distance:
                min_distance = dist
                nearest_wall = wall
        
        # Only assign if within reasonable distance (half wall thickness)
        if nearest_wall and min_distance < nearest_wall.thickness / 2:
            return nearest_wall
        
        return None
    
    def _point_to_line_distance(
        self, 
        point: Point2D, 
        line_start: Point2D, 
        line_end: Point2D
    ) -> float:
        """Calculate perpendicular distance from point to line segment."""
        dx = line_end.x - line_start.x
        dy = line_end.y - line_start.y
        
        length_sq = dx * dx + dy * dy
        if length_sq < 0.001:
            return point.distance_to(line_start)
        
        # Project point onto line
        t = max(0, min(1, (
            (point.x - line_start.x) * dx + 
            (point.y - line_start.y) * dy
        ) / length_sq))
        
        proj_x = line_start.x + t * dx
        proj_y = line_start.y + t * dy
        
        return ((point.x - proj_x) ** 2 + (point.y - proj_y) ** 2) ** 0.5


def get_standard_door_opening(door_leaf_size: tuple[int, int]) -> tuple[int, int]:
    """
    Get standard frame opening size for a door leaf.
    
    Args:
        door_leaf_size: (width, height) in mm
        
    Returns:
        (opening_width, opening_height) in mm
    """
    if door_leaf_size in STANDARD_DOOR_OPENINGS:
        return STANDARD_DOOR_OPENINGS[door_leaf_size]
    
    # Calculate manually
    return (
        door_leaf_size[0] + DOOR_WIDTH_CLEARANCE,
        door_leaf_size[1] + DOOR_HEIGHT_CLEARANCE,
    )


def get_cavity_slider_opening(
    leaf_width: int, 
    is_double: bool = False
) -> int:
    """
    Get cavity slider frame opening width.
    
    Args:
        leaf_width: Door leaf width in mm
        is_double: True for double cavity slider
        
    Returns:
        Frame opening width in mm
    """
    if is_double:
        return leaf_width * 4 + 80
    return leaf_width * 2 + 60
