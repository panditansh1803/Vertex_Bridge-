"""
Panelization Engine Module

Handles wall and roof panel generation logic.
"""

from dataclasses import dataclass
from typing import Optional

from ..models.cad_models import Wall, RoofPanel, Point2D, Point3D
from ..config import get_config


@dataclass
class PanelBreak:
    """Defines where to break a panel."""
    position: float  # Position along element in mm
    reason: str


@dataclass
class PanelizationResult:
    """Result of panelization."""
    panels: list[dict]
    breaks: list[PanelBreak]
    notes: list[str]


class PanelizationEngine:
    """
    Handles panel generation logic according to Vertex BD.
    
    From Vertex Guide:
    - Roof panels max: 2400mm x 6000mm
    - Wall panels: as needed for transport
    - Rafter spacing: 600mm (tile) or 1200mm (metal)
    
    Usage:
        engine = PanelizationEngine()
        result = engine.generate_roof_panels(roof_slope)
    """
    
    def __init__(self):
        self.config = get_config()
    
    def calculate_panel_breaks(
        self, 
        length: float,
        max_panel_size: float = 2400
    ) -> list[PanelBreak]:
        """
        Calculate where to break a panel.
        
        Args:
            length: Total length to panelize
            max_panel_size: Maximum panel dimension
            
        Returns:
            List of break positions
        """
        breaks = []
        
        if length <= max_panel_size:
            return breaks
        
        num_panels = int(length / max_panel_size) + 1
        panel_size = length / num_panels
        
        for i in range(1, num_panels):
            breaks.append(PanelBreak(
                position=i * panel_size,
                reason=f"Standard break at {panel_size:.0f}mm intervals"
            ))
        
        return breaks
    
    def validate_panel_dimensions(
        self, 
        width: float, 
        length: float
    ) -> tuple[bool, list[str]]:
        """
        Validate panel dimensions against limits.
        
        Returns:
            Tuple of (is_valid, list of issues)
        """
        issues = []
        settings = self.config.vertex_bd
        
        if width > settings.max_panel_width:
            issues.append(
                f"Width {width}mm exceeds max {settings.max_panel_width}mm"
            )
        
        if length > settings.max_panel_length:
            issues.append(
                f"Length {length}mm exceeds max {settings.max_panel_length}mm"
            )
        
        return len(issues) == 0, issues
    
    def get_rafter_spacing(self, roof_type: str = "metal") -> int:
        """Get rafter spacing based on roof type."""
        if roof_type == "tile":
            return self.config.vertex_bd.truss_spacing_tile
        return self.config.vertex_bd.truss_spacing_metal
