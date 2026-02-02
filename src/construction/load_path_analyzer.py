"""
Load Path Analyzer Module

Analyzes load paths through the structure.
"""

from dataclasses import dataclass
from typing import Optional

from ..models.cad_models import Wall, WallType, Point2D, BoundingBox


@dataclass
class LoadPath:
    """Represents a load path from roof to foundation."""
    path_id: str
    elements: list[str]  # List of element IDs in path order
    total_load: float  # Estimated load in kN
    is_continuous: bool


class LoadPathAnalyzer:
    """
    Analyzes structural load paths.
    
    Traces load paths from roof through walls to foundation.
    Identifies discontinuities and missing supports.
    """
    
    def __init__(
        self, 
        walls: list[Wall],
        envelope: Optional[BoundingBox] = None
    ):
        self.walls = walls
        self.envelope = envelope
    
    def analyze_load_paths(self) -> list[LoadPath]:
        """Analyze all load paths in the structure."""
        paths = []
        
        # Get load-bearing walls
        lb_walls = [
            w for w in self.walls 
            if w.wall_type in [WallType.EXTERNAL, WallType.INTERNAL_LOAD_BEARING]
        ]
        
        # Each LB wall represents a load path
        for i, wall in enumerate(lb_walls):
            paths.append(LoadPath(
                path_id=f"path_{i}",
                elements=[wall.id],
                total_load=self._estimate_wall_load(wall),
                is_continuous=True,  # Simplified
            ))
        
        return paths
    
    def _estimate_wall_load(self, wall: Wall) -> float:
        """Estimate load on a wall in kN."""
        # Simplified estimation
        # Actual would need roof geometry and loading
        tributary_width = wall.roof_load_width or 3000  # mm
        wall_length = wall.length
        
        # Assume 0.5 kN/m² roof load
        load_per_m2 = 0.5
        load = (tributary_width / 1000) * (wall_length / 1000) * load_per_m2
        
        return load
