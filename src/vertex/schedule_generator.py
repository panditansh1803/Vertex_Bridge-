"""
Schedule Generator Module

Generates queryable schedules from project analysis.
"""

import logging
from dataclasses import dataclass, field
from typing import Any

from ..models.cad_models import ProjectAnalysis, WallType, OpeningType

logger = logging.getLogger(__name__)


@dataclass
class ScheduleEntry:
    """A single row in a schedule."""
    id: str
    data: dict[str, Any]


@dataclass
class Schedule:
    """A queryable schedule/table."""
    name: str
    columns: list[str]
    entries: list[ScheduleEntry] = field(default_factory=list)
    
    def to_table(self) -> list[dict[str, Any]]:
        """Convert to list of dictionaries for display."""
        return [entry.data for entry in self.entries]
    
    def filter(self, **kwargs) -> list[ScheduleEntry]:
        """Filter entries by column values."""
        results = []
        for entry in self.entries:
            match = True
            for key, value in kwargs.items():
                if key in entry.data and entry.data[key] != value:
                    match = False
                    break
            if match:
                results.append(entry)
        return results
    
    def get_column_values(self, column: str) -> list[Any]:
        """Get all unique values for a column."""
        values = set()
        for entry in self.entries:
            if column in entry.data:
                values.add(entry.data[column])
        return sorted(list(values))


class ScheduleGenerator:
    """
    Generates schedules from project analysis.
    
    Schedules allow querying CAD data without reopening files:
    - Wall Schedule: sizes, types, heights
    - Door Schedule: sizes, types, quantities
    - Window Schedule: sizes, types, joinery heights
    - Truss Schedule: spans, spacing
    - Panel Schedule: dimensions, quantities
    
    Usage:
        generator = ScheduleGenerator(project)
        
        wall_schedule = generator.generate_wall_schedule()
        for entry in wall_schedule.filter(wall_type="external"):
            print(entry.data)
    """
    
    def __init__(self, project: ProjectAnalysis):
        self.project = project
    
    def generate_all_schedules(self) -> dict[str, Schedule]:
        """Generate all schedules."""
        return {
            "walls": self.generate_wall_schedule(),
            "doors": self.generate_door_schedule(),
            "windows": self.generate_window_schedule(),
            "trusses": self.generate_truss_schedule(),
            "panels": self.generate_panel_schedule(),
        }
    
    def generate_wall_schedule(self) -> Schedule:
        """Generate wall schedule."""
        schedule = Schedule(
            name="Wall Schedule",
            columns=[
                "ID", "Type", "Thickness (mm)", "Height (mm)", 
                "Length (mm)", "BMT", "Layer"
            ],
        )
        
        for wall in self.project.walls:
            schedule.entries.append(ScheduleEntry(
                id=wall.id,
                data={
                    "ID": wall.id,
                    "Type": wall.wall_type.value,
                    "Thickness (mm)": wall.thickness,
                    "Height (mm)": wall.height,
                    "Length (mm)": round(wall.length, 0),
                    "BMT": wall.bmt,
                    "Layer": wall.layer,
                }
            ))
        
        return schedule
    
    def generate_door_schedule(self) -> Schedule:
        """Generate door schedule."""
        schedule = Schedule(
            name="Door Schedule",
            columns=[
                "ID", "Type", "Width (mm)", "Height (mm)",
                "Header Height (mm)", "Wall ID", "Block Name"
            ],
        )
        
        for opening in self.project.openings:
            if opening.is_door:
                schedule.entries.append(ScheduleEntry(
                    id=opening.id,
                    data={
                        "ID": opening.id,
                        "Type": opening.opening_type.value,
                        "Width (mm)": opening.width,
                        "Height (mm)": opening.height,
                        "Header Height (mm)": opening.header_height,
                        "Wall ID": opening.parent_wall_id,
                        "Block Name": opening.block_name or "",
                    }
                ))
        
        return schedule
    
    def generate_window_schedule(self) -> Schedule:
        """Generate window schedule."""
        schedule = Schedule(
            name="Window Schedule",
            columns=[
                "ID", "Width (mm)", "Height (mm)", 
                "Sill Height (mm)", "Header Height (mm)", 
                "Wall ID", "Block Name"
            ],
        )
        
        for opening in self.project.openings:
            if opening.is_window:
                schedule.entries.append(ScheduleEntry(
                    id=opening.id,
                    data={
                        "ID": opening.id,
                        "Width (mm)": opening.width,
                        "Height (mm)": opening.height,
                        "Sill Height (mm)": opening.sill_height,
                        "Header Height (mm)": opening.header_height,
                        "Wall ID": opening.parent_wall_id,
                        "Block Name": opening.block_name or "",
                    }
                ))
        
        return schedule
    
    def generate_truss_schedule(self) -> Schedule:
        """Generate truss schedule."""
        schedule = Schedule(
            name="Truss Schedule",
            columns=[
                "ID", "Type", "Span (mm)", "Spacing (mm)",
                "Pitch (deg)", "Thickness (mm)", "Label"
            ],
        )
        
        for truss in self.project.trusses:
            schedule.entries.append(ScheduleEntry(
                id=truss.id,
                data={
                    "ID": truss.id,
                    "Type": truss.truss_type.value,
                    "Span (mm)": round(truss.span, 0),
                    "Spacing (mm)": truss.spacing,
                    "Pitch (deg)": truss.pitch,
                    "Thickness (mm)": truss.thickness,
                    "Label": truss.label,
                }
            ))
        
        return schedule
    
    def generate_panel_schedule(self) -> Schedule:
        """Generate panel schedule."""
        schedule = Schedule(
            name="Panel Schedule",
            columns=[
                "ID", "Type", "Width (mm)", "Length (mm)",
                "Pitch (deg)", "Rafter Spacing (mm)"
            ],
        )
        
        for panel in self.project.roof_panels:
            panel_type = "Standard"
            if panel.is_hip_corner:
                panel_type = "Hip Corner"
            elif panel.is_ridge:
                panel_type = "Ridge"
            elif panel.is_gable_end:
                panel_type = "Gable End"
            
            schedule.entries.append(ScheduleEntry(
                id=panel.id,
                data={
                    "ID": panel.id,
                    "Type": panel_type,
                    "Width (mm)": panel.width,
                    "Length (mm)": panel.length,
                    "Pitch (deg)": panel.pitch,
                    "Rafter Spacing (mm)": panel.rafter_spacing,
                }
            ))
        
        return schedule
    
    def get_summary_counts(self) -> dict[str, int]:
        """Get summary counts for all element types."""
        return {
            "Total Walls": len(self.project.walls),
            "External Walls": self.project.summary.external_walls,
            "Internal LB Walls": self.project.summary.internal_lb_walls,
            "Internal NLB Walls": self.project.summary.internal_nlb_walls,
            "Total Doors": self.project.summary.doors,
            "Total Windows": self.project.summary.windows,
            "Total Trusses": self.project.summary.total_trusses,
            "Roof Panels": self.project.summary.total_roof_panels,
            "Structural Elements": self.project.summary.total_structural_elements,
        }
