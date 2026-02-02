"""
Conflict Detector Module

Detects conflicts and inconsistencies in the project model.
"""

import logging
from dataclasses import dataclass
from typing import Optional

from ..models.cad_models import (
    ProjectAnalysis, Wall, Opening, Truss, Point2D,
    ValidationWarning, WarningSeverity
)

logger = logging.getLogger(__name__)


@dataclass
class Conflict:
    """Represents a detected conflict."""
    conflict_type: str
    element1_id: str
    element1_type: str
    element2_id: Optional[str]
    element2_type: Optional[str]
    description: str
    severity: WarningSeverity
    suggested_resolution: str


class ConflictDetector:
    """
    Detects conflicts between project elements.
    
    Conflict Types:
    - Geometric overlaps
    - Dimensional mismatches
    - Structural contradictions
    - Logical inconsistencies
    
    Usage:
        detector = ConflictDetector(project)
        conflicts = detector.detect_all()
    """
    
    def __init__(self, project: ProjectAnalysis):
        self.project = project
        self._conflicts: list[Conflict] = []
    
    def detect_all(self) -> list[Conflict]:
        """
        Run all conflict detection checks.
        
        Returns:
            List of detected conflicts
        """
        self._conflicts.clear()
        
        # Wall conflicts
        self._detect_wall_conflicts()
        
        # Opening conflicts
        self._detect_opening_conflicts()
        
        # Structural conflicts
        self._detect_structural_conflicts()
        
        # Convert to warnings
        self._add_conflicts_as_warnings()
        
        return self._conflicts
    
    def _detect_wall_conflicts(self) -> None:
        """Detect conflicts between walls."""
        walls = self.project.walls
        
        for i, wall1 in enumerate(walls):
            for wall2 in walls[i + 1:]:
                # Check for overlapping walls
                if self._walls_overlap(wall1, wall2):
                    self._conflicts.append(Conflict(
                        conflict_type="wall_overlap",
                        element1_id=wall1.id,
                        element1_type="wall",
                        element2_id=wall2.id,
                        element2_type="wall",
                        description=f"Walls {wall1.id} and {wall2.id} overlap",
                        severity=WarningSeverity.WARNING,
                        suggested_resolution="Check wall positions and adjust"
                    ))
                
                # Check for mismatched connections
                if self._walls_should_connect(wall1, wall2):
                    if not self._walls_properly_connected(wall1, wall2):
                        self._conflicts.append(Conflict(
                            conflict_type="wall_connection",
                            element1_id=wall1.id,
                            element1_type="wall",
                            element2_id=wall2.id,
                            element2_type="wall",
                            description=(
                                f"Walls {wall1.id} and {wall2.id} should be connected "
                                f"but connection is missing"
                            ),
                            severity=WarningSeverity.WARNING,
                            suggested_resolution=(
                                "Create T connection or corner connection in Vertex BD"
                            )
                        ))
    
    def _detect_opening_conflicts(self) -> None:
        """Detect conflicts with openings."""
        for opening in self.project.openings:
            parent_wall = self.project.get_wall_by_id(opening.parent_wall_id)
            
            if not parent_wall:
                self._conflicts.append(Conflict(
                    conflict_type="orphan_opening",
                    element1_id=opening.id,
                    element1_type="opening",
                    element2_id=None,
                    element2_type=None,
                    description=f"Opening {opening.id} has no parent wall",
                    severity=WarningSeverity.ERROR,
                    suggested_resolution="Assign opening to a wall"
                ))
                continue
            
            # Check opening fits in wall
            if opening.height > parent_wall.height:
                self._conflicts.append(Conflict(
                    conflict_type="opening_exceeds_wall",
                    element1_id=opening.id,
                    element1_type="opening",
                    element2_id=parent_wall.id,
                    element2_type="wall",
                    description=(
                        f"Opening {opening.id} height ({opening.height}mm) exceeds "
                        f"wall {parent_wall.id} height ({parent_wall.height}mm)"
                    ),
                    severity=WarningSeverity.ERROR,
                    suggested_resolution="Reduce opening height or increase wall height"
                ))
            
            # Check opening doesn't extend beyond wall length
            wall_length = parent_wall.length
            if opening.position_along_wall + opening.width > wall_length:
                self._conflicts.append(Conflict(
                    conflict_type="opening_beyond_wall",
                    element1_id=opening.id,
                    element1_type="opening",
                    element2_id=parent_wall.id,
                    element2_type="wall",
                    description=(
                        f"Opening {opening.id} extends beyond wall {parent_wall.id} length"
                    ),
                    severity=WarningSeverity.ERROR,
                    suggested_resolution="Reposition opening within wall"
                ))
            
            # Check for overlapping openings in same wall
            wall_openings = self.project.get_openings_for_wall(parent_wall.id)
            for other in wall_openings:
                if other.id != opening.id:
                    if self._openings_overlap(opening, other):
                        self._conflicts.append(Conflict(
                            conflict_type="opening_overlap",
                            element1_id=opening.id,
                            element1_type="opening",
                            element2_id=other.id,
                            element2_type="opening",
                            description=(
                                f"Openings {opening.id} and {other.id} overlap in wall"
                            ),
                            severity=WarningSeverity.ERROR,
                            suggested_resolution="Reposition one of the openings"
                        ))
    
    def _detect_structural_conflicts(self) -> None:
        """Detect structural conflicts."""
        # Check truss-wall alignment
        for truss in self.project.trusses:
            # Trusses should bear on walls
            if not truss.bearing_wall_ids:
                self._conflicts.append(Conflict(
                    conflict_type="unsupported_truss",
                    element1_id=truss.id,
                    element1_type="truss",
                    element2_id=None,
                    element2_type=None,
                    description=f"Truss {truss.id} has no defined bearing walls",
                    severity=WarningSeverity.WARNING,
                    suggested_resolution="Ensure truss bears on load-bearing walls"
                ))
    
    def _walls_overlap(self, wall1: Wall, wall2: Wall) -> bool:
        """Check if two walls geometrically overlap."""
        # Simplified check - walls overlap if centerlines intersect
        # and they're not connected at endpoints
        
        # Check if lines intersect
        # Using cross product method
        def ccw(A: Point2D, B: Point2D, C: Point2D) -> bool:
            return (C.y - A.y) * (B.x - A.x) > (B.y - A.y) * (C.x - A.x)
        
        A, B = wall1.start_point, wall1.end_point
        C, D = wall2.start_point, wall2.end_point
        
        if ccw(A, C, D) != ccw(B, C, D) and ccw(A, B, C) != ccw(A, B, D):
            # Lines intersect - but might be intentional connection
            # Check if intersection is at endpoints
            if self._points_near(A, C) or self._points_near(A, D):
                return False
            if self._points_near(B, C) or self._points_near(B, D):
                return False
            return True
        
        return False
    
    def _walls_should_connect(self, wall1: Wall, wall2: Wall) -> bool:
        """Check if walls should be connected based on proximity."""
        tolerance = 50  # 50mm
        
        # Check endpoint proximity
        endpoints = [
            (wall1.start_point, wall2.start_point),
            (wall1.start_point, wall2.end_point),
            (wall1.end_point, wall2.start_point),
            (wall1.end_point, wall2.end_point),
        ]
        
        for p1, p2 in endpoints:
            if self._points_near(p1, p2, tolerance):
                return True
        
        return False
    
    def _walls_properly_connected(self, wall1: Wall, wall2: Wall) -> bool:
        """Check if walls are properly connected."""
        return (
            wall1.id in wall2.connected_wall_ids or 
            wall2.id in wall1.connected_wall_ids
        )
    
    def _openings_overlap(self, op1: Opening, op2: Opening) -> bool:
        """Check if two openings overlap horizontally."""
        start1 = op1.position_along_wall
        end1 = start1 + op1.width
        start2 = op2.position_along_wall
        end2 = start2 + op2.width
        
        return start1 < end2 and start2 < end1
    
    def _points_near(
        self, 
        p1: Point2D, 
        p2: Point2D, 
        tolerance: float = 1.0
    ) -> bool:
        """Check if two points are within tolerance."""
        return p1.distance_to(p2) < tolerance
    
    def _add_conflicts_as_warnings(self) -> None:
        """Convert conflicts to project warnings."""
        for conflict in self._conflicts:
            self.project.warnings.append(ValidationWarning(
                id=f"conflict_{len(self.project.warnings)}",
                severity=conflict.severity,
                category=conflict.conflict_type,
                message=conflict.description,
                element_id=conflict.element1_id,
                element_type=conflict.element1_type,
                suggested_fix=conflict.suggested_resolution,
            ))
