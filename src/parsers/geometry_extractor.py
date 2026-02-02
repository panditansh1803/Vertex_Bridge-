"""
Geometry Extractor Module

Extracts and processes wall, opening, and structural geometry from
classified CAD layers.
"""

import uuid
import logging
from dataclasses import dataclass
from typing import Optional
from collections import defaultdict

from .dwg_parser import CADDocument, CADLine, CADBlock
from .layer_analyzer import LayerAnalyzer, LayerType
from ..models.cad_models import Point2D, Wall, WallType, Opening, OpeningType
from ..config import get_config

logger = logging.getLogger(__name__)


@dataclass
class WallCandidate:
    """Intermediate wall representation before classification."""
    id: str
    lines: list[CADLine]
    centerline_start: Point2D
    centerline_end: Point2D
    thickness: float
    layer: str


@dataclass
class OpeningCandidate:
    """Intermediate opening representation before classification."""
    id: str
    block: CADBlock
    width: float
    height: float
    position: Point2D
    opening_type: str  # From block name


class GeometryExtractor:
    """
    Extracts wall and opening geometry from CAD documents.
    
    Uses classified layers to focus on relevant geometry and
    applies geometric reasoning to identify walls and openings.
    
    Usage:
        extractor = GeometryExtractor(cad_document)
        walls = extractor.extract_walls()
        openings = extractor.extract_openings()
    """
    
    def __init__(self, document: CADDocument):
        self.document = document
        self.config = get_config()
        
        # Analyze layers
        self.layer_analyzer = LayerAnalyzer(document)
        self.layer_analyzer.classify_all()
        
        # Tolerance for geometric operations
        self.tolerance = self.config.cad_parser.point_tolerance
    
    def extract_walls(self) -> list[Wall]:
        """
        Extract wall elements from the CAD document.
        
        Process:
        1. Get lines from wall layers
        2. Group parallel lines into wall candidates
        3. Infer wall thickness from line spacing
        4. Create Wall objects
        
        Returns:
            List of Wall objects
        """
        walls: list[Wall] = []
        
        # Get wall layers
        wall_layers = self.layer_analyzer.get_layers_by_type(LayerType.WALL)
        wall_layer_names = {cl.layer.name for cl in wall_layers}
        
        if not wall_layer_names:
            logger.warning("No wall layers detected")
            return walls
        
        # Get lines on wall layers
        wall_lines = [
            line for line in self.document.lines
            if line.layer in wall_layer_names
        ]
        
        logger.info(f"Found {len(wall_lines)} lines on {len(wall_layer_names)} wall layers")
        
        # Group lines by orientation and proximity
        candidates = self._find_wall_candidates(wall_lines)
        
        # Convert candidates to Wall objects
        for candidate in candidates:
            wall = self._candidate_to_wall(candidate)
            if wall:
                walls.append(wall)
        
        logger.info(f"Extracted {len(walls)} walls")
        return walls
    
    def extract_openings(self) -> list[Opening]:
        """
        Extract door and window openings from CAD blocks.
        
        Process:
        1. Get blocks from door/window layers
        2. Analyze block names and attributes
        3. Infer opening dimensions
        4. Create Opening objects
        
        Returns:
            List of Opening objects
        """
        openings: list[Opening] = []
        
        # Get door layers
        door_layers = self.layer_analyzer.get_layers_by_type(LayerType.DOOR)
        door_layer_names = {cl.layer.name for cl in door_layers}
        
        # Get window layers
        window_layers = self.layer_analyzer.get_layers_by_type(LayerType.WINDOW)
        window_layer_names = {cl.layer.name for cl in window_layers}
        
        # Process door blocks
        for block in self.document.blocks:
            if block.layer in door_layer_names:
                opening = self._block_to_opening(block, OpeningType.DOOR_INTERNAL)
                if opening:
                    openings.append(opening)
            
            elif block.layer in window_layer_names:
                opening = self._block_to_opening(block, OpeningType.WINDOW)
                if opening:
                    openings.append(opening)
            
            # Also check block names for generic layers
            else:
                opening = self._infer_opening_from_block(block)
                if opening:
                    openings.append(opening)
        
        logger.info(f"Extracted {len(openings)} openings")
        return openings
    
    def extract_dimensions(self) -> dict[str, list[float]]:
        """
        Extract and categorize dimensions from the document.
        
        Returns:
            Dict mapping categories to lists of dimension values
        """
        result: dict[str, list[float]] = defaultdict(list)
        
        for dim in self.document.dimensions:
            # Categorize by value ranges
            value = dim.value
            
            if 500 <= value <= 1500:
                result["door_widths"].append(value)
            elif 1500 <= value <= 6000:
                result["window_widths"].append(value)
            elif 2000 <= value <= 4000:
                result["heights"].append(value)
            elif value > 1000:
                result["lengths"].append(value)
        
        return dict(result)
    
    def _find_wall_candidates(self, lines: list[CADLine]) -> list[WallCandidate]:
        """
        Group parallel lines that likely represent walls.
        
        Walls in CAD are often drawn as two parallel lines (inner/outer faces).
        This method groups these lines and infers the centerline and thickness.
        """
        candidates: list[WallCandidate] = []
        used_lines: set[str] = set()
        
        # Standard wall thicknesses to check
        standard_thicknesses = [70, 89, 90, 140, 150, 200]
        
        for line in lines:
            if line.id in used_lines:
                continue
            
            # Find parallel lines at standard wall distances
            parallels = self._find_parallel_lines(line, lines, standard_thicknesses)
            
            if parallels:
                # Use closest parallel at standard thickness
                parallel, thickness = parallels[0]
                
                # Calculate centerline
                center_start = Point2D(
                    (line.start_point.x + parallel.start_point.x) / 2,
                    (line.start_point.y + parallel.start_point.y) / 2
                )
                center_end = Point2D(
                    (line.end_point.x + parallel.end_point.x) / 2,
                    (line.end_point.y + parallel.end_point.y) / 2
                )
                
                candidates.append(WallCandidate(
                    id=str(uuid.uuid4())[:8],
                    lines=[line, parallel],
                    centerline_start=center_start,
                    centerline_end=center_end,
                    thickness=thickness,
                    layer=line.layer,
                ))
                
                used_lines.add(line.id)
                used_lines.add(parallel.id)
            
            else:
                # Single line - assume it's a centerline
                # Default to 90mm walls (most common)
                candidates.append(WallCandidate(
                    id=str(uuid.uuid4())[:8],
                    lines=[line],
                    centerline_start=line.start_point,
                    centerline_end=line.end_point,
                    thickness=90,  # Default
                    layer=line.layer,
                ))
                used_lines.add(line.id)
        
        return candidates
    
    def _find_parallel_lines(
        self, 
        line: CADLine, 
        all_lines: list[CADLine],
        thicknesses: list[int]
    ) -> list[tuple[CADLine, float]]:
        """
        Find lines parallel to the given line at standard wall thicknesses.
        
        Returns list of (parallel_line, thickness) tuples sorted by thickness.
        """
        result: list[tuple[CADLine, float]] = []
        
        # Line direction vector
        dx = line.end_point.x - line.start_point.x
        dy = line.end_point.y - line.start_point.y
        length = (dx * dx + dy * dy) ** 0.5
        
        if length < 1:
            return result
        
        # Unit normal vector
        nx = -dy / length
        ny = dx / length
        
        for other in all_lines:
            if other.id == line.id:
                continue
            
            # Check if parallel (similar direction)
            odx = other.end_point.x - other.start_point.x
            ody = other.end_point.y - other.start_point.y
            olength = (odx * odx + ody * ody) ** 0.5
            
            if olength < 1:
                continue
            
            # Cross product to check parallelism
            cross = dx * ody - dy * odx
            if abs(cross) > length * olength * 0.1:  # Not parallel
                continue
            
            # Calculate perpendicular distance
            mid_x = (line.start_point.x + line.end_point.x) / 2
            mid_y = (line.start_point.y + line.end_point.y) / 2
            omid_x = (other.start_point.x + other.end_point.x) / 2
            omid_y = (other.start_point.y + other.end_point.y) / 2
            
            dist = abs(nx * (omid_x - mid_x) + ny * (omid_y - mid_y))
            
            # Check if distance matches a standard thickness
            for thickness in thicknesses:
                if abs(dist - thickness) < 5:  # 5mm tolerance
                    result.append((other, thickness))
                    break
        
        # Sort by thickness
        result.sort(key=lambda x: x[1])
        return result
    
    def _candidate_to_wall(self, candidate: WallCandidate) -> Optional[Wall]:
        """Convert a wall candidate to a Wall object."""
        # Skip very short walls
        length = candidate.centerline_start.distance_to(candidate.centerline_end)
        if length < 100:  # Less than 100mm
            return None
        
        # Initial classification (will be refined later)
        wall_type = WallType.UNKNOWN
        bmt = 0.75  # Default BMT
        
        return Wall(
            id=candidate.id,
            start_point=candidate.centerline_start,
            end_point=candidate.centerline_end,
            thickness=candidate.thickness,
            height=2700,  # Default, will be refined
            wall_type=wall_type,
            bmt=bmt,
            layer=candidate.layer,
        )
    
    def _block_to_opening(
        self, 
        block: CADBlock, 
        opening_type: OpeningType
    ) -> Optional[Opening]:
        """Convert a CAD block to an Opening object."""
        # Try to get dimensions from attributes
        width = self._get_dimension_from_attributes(block, ["WIDTH", "W", "SIZE"])
        height = self._get_dimension_from_attributes(block, ["HEIGHT", "H", "HT"])
        
        # Use scale as fallback for dimensions
        if width is None:
            width = abs(block.scale_x) * 900  # Default window width
        if height is None:
            height = abs(block.scale_y) * 1200  # Default window height
        
        # Standard joinery height
        header_height = 2130  # Default
        sill_height = header_height - height
        
        return Opening(
            id=str(uuid.uuid4())[:8],
            opening_type=opening_type,
            width=width,
            height=height,
            sill_height=max(0, sill_height),
            header_height=header_height,
            parent_wall_id="",  # Will be assigned later
            layer=block.layer,
            block_name=block.name,
        )
    
    def _infer_opening_from_block(self, block: CADBlock) -> Optional[Opening]:
        """Infer opening type from block name."""
        name = block.name.upper()
        
        # Door patterns
        door_patterns = ["DOOR", "DR", "D-", "ENTRY", "SLIDER"]
        for pattern in door_patterns:
            if pattern in name:
                return self._block_to_opening(block, OpeningType.DOOR_INTERNAL)
        
        # Window patterns
        window_patterns = ["WINDOW", "WIN", "W-", "GLAZ"]
        for pattern in window_patterns:
            if pattern in name:
                return self._block_to_opening(block, OpeningType.WINDOW)
        
        return None
    
    def _get_dimension_from_attributes(
        self, 
        block: CADBlock, 
        keys: list[str]
    ) -> Optional[float]:
        """Try to extract a dimension value from block attributes."""
        for key in keys:
            if key in block.attributes:
                try:
                    value = float(block.attributes[key])
                    return value
                except ValueError:
                    continue
        return None
