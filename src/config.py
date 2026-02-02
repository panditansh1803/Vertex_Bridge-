"""
Bridge Configuration Module

Central configuration for all system settings.
"""

import os
from pathlib import Path
from typing import Optional
from pydantic import BaseModel, Field


class CADParserSettings(BaseModel):
    """Settings for CAD file parsing."""
    
    # Supported file extensions
    supported_extensions: list[str] = [".dwg", ".dxf"]
    
    # Layer name patterns for auto-detection
    wall_layer_patterns: list[str] = [
        "WALL", "A-WALL", "WALLS", "A-WALLS", 
        "WALL-EXTR", "WALL-INT", "FRAME"
    ]
    door_layer_patterns: list[str] = [
        "DOOR", "A-DOOR", "DOORS", "OPENING"
    ]
    window_layer_patterns: list[str] = [
        "WINDOW", "A-WINDOW", "WINDOWS", "GLAZ"
    ]
    dimension_layer_patterns: list[str] = [
        "DIM", "DIMENSION", "DIMS", "A-DIM", "A-ANNO-DIM"
    ]
    grid_layer_patterns: list[str] = [
        "GRID", "A-GRID", "GRIDS", "COLUMN-GRID"
    ]
    
    # Geometry tolerances (in mm)
    point_tolerance: float = 1.0
    line_tolerance: float = 0.5


class VertexBDSettings(BaseModel):
    """Settings for Vertex BD guidance generation."""
    
    # Standard wall specifications from Vertex Guide
    external_wall_min_bmt: float = 0.75  # mm
    internal_lb_min_bmt: float = 0.75  # mm
    internal_nlb_min_bmt: float = 0.55  # mm
    
    # Standard wall thicknesses
    wall_thicknesses: list[int] = [70, 89, 90, 140, 150]
    
    # Standard heights
    min_wall_height: int = 2440  # mm
    standard_joinery_heights: list[int] = [2100, 2400]  # mm
    
    # Truss settings
    truss_thickness: int = 45  # mm (standard)
    truss_spacing_metal: int = 1200  # mm for colorbond
    truss_spacing_tile: int = 600  # mm for tile roof
    max_truss_length: int = 12000  # mm
    hip_drop: int = 90  # mm
    
    # Roof panel limits
    max_panel_width: int = 2400  # mm
    max_panel_length: int = 6000  # mm
    
    # Span limits
    max_span_without_lb: int = 6200  # mm
    
    # Opening clearances (mm)
    header_clearance: int = 30
    sill_clearance: int = 30
    door_width_clearance: int = 53
    door_height_clearance: int = 60


class ProjectSettings(BaseModel):
    """Project file and storage settings."""
    
    # Base directory
    base_dir: Path = Field(default_factory=lambda: Path(__file__).parent.parent)
    
    # Data directories
    @property
    def data_dir(self) -> Path:
        return self.base_dir / "data"
    
    @property
    def uploads_dir(self) -> Path:
        return self.base_dir / "uploads"
    
    @property
    def vertex_rules_path(self) -> Path:
        return self.data_dir / "vertex_rules.json"
    
    @property
    def vertex_guide_path(self) -> Path:
        return self.base_dir / "Vertex_Master_Guide.txt"
    
    # Database
    database_url: str = "sqlite+aiosqlite:///./bridge.db"


class ValidationSettings(BaseModel):
    """Engineering validation thresholds."""
    
    # Warnings
    warn_span_threshold: int = 5500  # Warn when approaching max span
    warn_truss_length_threshold: int = 10000  # Warn when truss getting long
    
    # Errors
    max_roof_overhang_single: int = 900  # mm, single profile
    max_roof_overhang_boxed: int = 1500  # mm, boxed section
    
    # Minimum clearances
    min_post_to_door_clearance: int = 35  # mm


class Config(BaseModel):
    """Main configuration class aggregating all settings."""
    
    cad_parser: CADParserSettings = Field(default_factory=CADParserSettings)
    vertex_bd: VertexBDSettings = Field(default_factory=VertexBDSettings)
    project: ProjectSettings = Field(default_factory=ProjectSettings)
    validation: ValidationSettings = Field(default_factory=ValidationSettings)
    
    # API settings
    api_title: str = "Bridge CAD Analysis API"
    api_version: str = "1.0.0"
    api_description: str = "Industry-grade CAD analysis and Vertex BD guidance system"
    
    # Debug mode
    debug: bool = Field(default_factory=lambda: os.getenv("DEBUG", "false").lower() == "true")


# Global config instance
config = Config()


def get_config() -> Config:
    """Get the global configuration instance."""
    return config
