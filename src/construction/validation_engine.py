"""
Validation Engine Module

Validates project data against engineering rules and Vertex BD requirements.
"""

import logging
from dataclasses import dataclass
from typing import Optional

from ..models.cad_models import (
    ProjectAnalysis, Wall, WallType, Opening, Truss,
    ValidationWarning, WarningSeverity
)
from ..config import get_config

logger = logging.getLogger(__name__)


@dataclass
class ValidationResult:
    """Result of validation check."""
    is_valid: bool
    warnings: list[ValidationWarning]
    errors: list[ValidationWarning]
    critical: list[ValidationWarning]


class ValidationEngine:
    """
    Engineering validation engine.
    
    Validates project data against:
    - Vertex BD manual requirements
    - Steel framing standards
    - BMT requirements
    - Span limits
    - Opening clearances
    
    Usage:
        validator = ValidationEngine(project_analysis)
        result = validator.validate_all()
    """
    
    def __init__(self, project: ProjectAnalysis):
        self.project = project
        self.config = get_config()
        self._warnings: list[ValidationWarning] = []
    
    def validate_all(self) -> ValidationResult:
        """
        Run all validation checks.
        
        Returns:
            ValidationResult with all issues found
        """
        self._warnings.clear()
        
        # Wall validations
        self._validate_walls()
        
        # Opening validations
        self._validate_openings()
        
        # Truss validations
        self._validate_trusses()
        
        # Span validations
        self._validate_spans()
        
        # Update project warnings
        self.project.warnings = self._warnings
        
        # Categorize by severity
        errors = [w for w in self._warnings if w.severity == WarningSeverity.ERROR]
        critical = [w for w in self._warnings if w.severity == WarningSeverity.CRITICAL]
        warnings = [w for w in self._warnings if w.severity == WarningSeverity.WARNING]
        
        return ValidationResult(
            is_valid=len(errors) == 0 and len(critical) == 0,
            warnings=warnings,
            errors=errors,
            critical=critical,
        )
    
    def _validate_walls(self) -> None:
        """Validate wall specifications."""
        vertex_settings = self.config.vertex_bd
        
        for wall in self.project.walls:
            # Check BMT requirements
            if wall.wall_type == WallType.EXTERNAL:
                if wall.bmt < vertex_settings.external_wall_min_bmt:
                    self._add_warning(
                        severity=WarningSeverity.ERROR,
                        category="bmt",
                        message=(
                            f"External wall {wall.id} has BMT {wall.bmt}mm, "
                            f"minimum required is {vertex_settings.external_wall_min_bmt}mm"
                        ),
                        element_id=wall.id,
                        element_type="wall",
                        suggested_fix=f"Change wall to {vertex_settings.external_wall_min_bmt} BMT"
                    )
            
            elif wall.wall_type == WallType.INTERNAL_LOAD_BEARING:
                if wall.bmt < vertex_settings.internal_lb_min_bmt:
                    self._add_warning(
                        severity=WarningSeverity.ERROR,
                        category="bmt",
                        message=(
                            f"Internal LB wall {wall.id} has BMT {wall.bmt}mm, "
                            f"minimum required is {vertex_settings.internal_lb_min_bmt}mm"
                        ),
                        element_id=wall.id,
                        element_type="wall",
                        suggested_fix=f"Change wall to {vertex_settings.internal_lb_min_bmt} BMT"
                    )
            
            elif wall.wall_type == WallType.INTERNAL_NON_LOAD_BEARING:
                if wall.bmt < vertex_settings.internal_nlb_min_bmt:
                    self._add_warning(
                        severity=WarningSeverity.WARNING,
                        category="bmt",
                        message=(
                            f"Internal NLB wall {wall.id} has BMT {wall.bmt}mm, "
                            f"minimum required is {vertex_settings.internal_nlb_min_bmt}mm"
                        ),
                        element_id=wall.id,
                        element_type="wall",
                        suggested_fix=f"Change wall to {vertex_settings.internal_nlb_min_bmt} BMT"
                    )
            
            # Check wall height
            if wall.height < vertex_settings.min_wall_height:
                self._add_warning(
                    severity=WarningSeverity.WARNING,
                    category="dimension",
                    message=(
                        f"Wall {wall.id} height {wall.height}mm is below "
                        f"minimum {vertex_settings.min_wall_height}mm"
                    ),
                    element_id=wall.id,
                    element_type="wall",
                    suggested_fix=f"Set wall height to minimum {vertex_settings.min_wall_height}mm"
                )
            
            # Check 90mm wall note (from Vertex Guide)
            if wall.thickness == 90:
                self._add_warning(
                    severity=WarningSeverity.INFO,
                    category="dimension",
                    message=(
                        f"90mm wall {wall.id}: SF 89mm profile creates 1mm gap. "
                        f"External: gap inside, Internal: center in 90mm wall"
                    ),
                    element_id=wall.id,
                    element_type="wall"
                )
    
    def _validate_openings(self) -> None:
        """Validate opening specifications."""
        vertex_settings = self.config.vertex_bd
        
        for opening in self.project.openings:
            # Get parent wall
            parent_wall = self.project.get_wall_by_id(opening.parent_wall_id)
            
            # Check header height against joinery heights
            if opening.header_height not in [2130, 2430]:
                self._add_warning(
                    severity=WarningSeverity.INFO,
                    category="dimension",
                    message=(
                        f"Opening {opening.id} header height {opening.header_height}mm "
                        f"is non-standard (standard: 2130mm or 2430mm)"
                    ),
                    element_id=opening.id,
                    element_type="opening"
                )
            
            # Check door clearance from wall corner
            if opening.is_door and opening.position_along_wall < 35:
                self._add_warning(
                    severity=WarningSeverity.WARNING,
                    category="clearance",
                    message=(
                        f"Door {opening.id} is {opening.position_along_wall}mm from wall corner, "
                        f"minimum is 35mm (from Vertex Guide Step 10)"
                    ),
                    element_id=opening.id,
                    element_type="opening",
                    suggested_fix="Move door to at least 35mm from wall corner",
                    vertex_action="Right click > Properties > Adjust position"
                )
            
            # Check cavity slider wall thickness
            if opening.is_cavity_slider and parent_wall:
                if parent_wall.thickness != 90:
                    self._add_warning(
                        severity=WarningSeverity.ERROR,
                        category="compatibility",
                        message=(
                            f"Cavity slider {opening.id} is in {parent_wall.thickness}mm wall, "
                            f"must be in 90mm wall (from Vertex Guide Step 10)"
                        ),
                        element_id=opening.id,
                        element_type="opening",
                        suggested_fix="Change wall to 90mm or use different door type"
                    )
    
    def _validate_trusses(self) -> None:
        """Validate truss specifications."""
        vertex_settings = self.config.vertex_bd
        
        for truss in self.project.trusses:
            # Check truss length
            if truss.length > vertex_settings.max_truss_length:
                self._add_warning(
                    severity=WarningSeverity.ERROR,
                    category="span",
                    message=(
                        f"Truss {truss.id} length {truss.length:.0f}mm exceeds maximum "
                        f"{vertex_settings.max_truss_length}mm"
                    ),
                    element_id=truss.id,
                    element_type="truss",
                    suggested_fix=(
                        "Split truss on load-bearing wall, move one group 45mm "
                        "(from Vertex Guide Step 13)"
                    ),
                    vertex_action="Select truss > Clip on LB wall"
                )
            
            # Check spacing
            valid_spacings = [
                vertex_settings.truss_spacing_metal,
                vertex_settings.truss_spacing_tile
            ]
            if truss.spacing not in valid_spacings:
                self._add_warning(
                    severity=WarningSeverity.WARNING,
                    category="spacing",
                    message=(
                        f"Truss {truss.id} spacing {truss.spacing}mm is non-standard "
                        f"(standard: 600mm tile, 1200mm metal)"
                    ),
                    element_id=truss.id,
                    element_type="truss"
                )
    
    def _validate_spans(self) -> None:
        """Validate structural spans."""
        vertex_settings = self.config.vertex_bd
        
        # Get load-bearing walls
        lb_walls = [
            w for w in self.project.walls 
            if w.wall_type in [WallType.EXTERNAL, WallType.INTERNAL_LOAD_BEARING]
        ]
        
        if not lb_walls:
            self._add_warning(
                severity=WarningSeverity.WARNING,
                category="structure",
                message="No load-bearing walls detected - verify structural layout"
            )
            return
        
        # Basic span check (would need more sophisticated spatial analysis)
        # For now, check maximum distance between parallel LB walls
        horizontal_walls = sorted(
            [w for w in lb_walls if w.is_horizontal],
            key=lambda w: w.start_point.y
        )
        
        for i in range(len(horizontal_walls) - 1):
            span = abs(
                horizontal_walls[i + 1].start_point.y - 
                horizontal_walls[i].start_point.y
            )
            if span > vertex_settings.max_span_without_lb:
                self._add_warning(
                    severity=WarningSeverity.WARNING,
                    category="span",
                    message=(
                        f"Span of {span:.0f}mm between walls exceeds recommended "
                        f"maximum of {vertex_settings.max_span_without_lb}mm"
                    ),
                    suggested_fix="Add internal load-bearing wall or structural beam"
                )
    
    def _add_warning(
        self,
        severity: WarningSeverity,
        category: str,
        message: str,
        element_id: Optional[str] = None,
        element_type: Optional[str] = None,
        suggested_fix: Optional[str] = None,
        vertex_action: Optional[str] = None,
    ) -> None:
        """Add a validation warning."""
        warning_id = f"{category}_{len(self._warnings)}"
        
        self._warnings.append(ValidationWarning(
            id=warning_id,
            severity=severity,
            category=category,
            message=message,
            element_id=element_id,
            element_type=element_type,
            suggested_fix=suggested_fix,
            vertex_action=vertex_action,
        ))
