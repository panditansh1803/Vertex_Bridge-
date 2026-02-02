"""
DWG/DXF Parser Module

Parses CAD files and extracts geometry, layers, blocks, and dimensions.
Supports DXF natively via ezdxf. DWG files require conversion.
"""

import os
import uuid
import logging
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field

import ezdxf
from ezdxf.document import Drawing
from ezdxf.entities import DXFEntity, Line, LWPolyline, Polyline, Insert, Dimension

from ..models.cad_models import Point2D, BoundingBox
from ..config import get_config

logger = logging.getLogger(__name__)


@dataclass
class CADLayer:
    """Represents a CAD layer with its properties."""
    name: str
    color: int
    is_visible: bool = True
    is_frozen: bool = False
    entity_count: int = 0


@dataclass
class CADBlock:
    """Represents a CAD block/symbol."""
    name: str
    insertion_point: Point2D
    rotation: float = 0.0
    scale_x: float = 1.0
    scale_y: float = 1.0
    attributes: dict[str, str] = field(default_factory=dict)
    layer: str = ""


@dataclass
class CADDimension:
    """Represents a dimension annotation."""
    id: str
    dimension_type: str  # "linear", "aligned", "angular", "radial"
    value: float  # Measured value in mm
    text: str  # Display text
    start_point: Point2D
    end_point: Point2D
    layer: str = ""


@dataclass
class CADLine:
    """Represents a line or polyline segment."""
    id: str
    start_point: Point2D
    end_point: Point2D
    layer: str
    color: int = 256  # ByLayer
    line_type: str = "CONTINUOUS"
    
    @property
    def length(self) -> float:
        return self.start_point.distance_to(self.end_point)
    
    @property
    def is_horizontal(self) -> bool:
        return abs(self.end_point.y - self.start_point.y) < 1.0
    
    @property
    def is_vertical(self) -> bool:
        return abs(self.end_point.x - self.start_point.x) < 1.0


@dataclass
class CADDocument:
    """
    Parsed CAD document containing all extracted data.
    
    This is the raw extraction result before reasoning/classification.
    """
    file_path: str
    file_name: str
    file_type: str  # "dxf" or "dwg"
    
    # Extracted data
    layers: list[CADLayer] = field(default_factory=list)
    blocks: list[CADBlock] = field(default_factory=list)
    dimensions: list[CADDimension] = field(default_factory=list)
    lines: list[CADLine] = field(default_factory=list)
    
    # Document metadata
    units: str = "mm"
    bounding_box: Optional[BoundingBox] = None
    
    # Parsing stats
    total_entities: int = 0
    parsed_entities: int = 0
    
    def get_lines_on_layer(self, layer_name: str) -> list[CADLine]:
        """Get all lines on a specific layer."""
        return [l for l in self.lines if l.layer.upper() == layer_name.upper()]
    
    def get_blocks_by_name(self, block_name: str) -> list[CADBlock]:
        """Get all block insertions matching a name pattern."""
        return [b for b in self.blocks if block_name.upper() in b.name.upper()]


class CADParser:
    """
    CAD file parser for DWG/DXF files.
    
    Usage:
        parser = CADParser()
        doc = parser.parse("floor_plan.dxf")
        
        # Access extracted data
        for layer in doc.layers:
            print(f"Layer: {layer.name}, Entities: {layer.entity_count}")
    """
    
    def __init__(self):
        self.config = get_config()
        self._doc: Optional[Drawing] = None
    
    def parse(self, file_path: str) -> CADDocument:
        """
        Parse a CAD file and extract all relevant data.
        
        Args:
            file_path: Path to DWG or DXF file
            
        Returns:
            CADDocument with all extracted data
        """
        path = Path(file_path)
        
        if not path.exists():
            raise FileNotFoundError(f"CAD file not found: {file_path}")
        
        file_type = path.suffix.lower().lstrip(".")
        
        if file_type not in ["dxf", "dwg"]:
            raise ValueError(f"Unsupported file type: {file_type}")
        
        # DWG requires conversion to DXF
        if file_type == "dwg":
            dxf_path = self._convert_dwg_to_dxf(path)
            if dxf_path:
                path = dxf_path
                file_type = "dxf"
            else:
                raise ValueError(
                    "DWG to DXF conversion failed. Please install ODA File Converter "
                    "or provide a DXF file directly."
                )
        
        # Parse DXF
        logger.info(f"Parsing DXF file: {path}")
        self._doc = ezdxf.readfile(str(path))
        
        # Create document
        doc = CADDocument(
            file_path=str(file_path),
            file_name=Path(file_path).name,
            file_type=file_type,
        )
        
        # Extract data
        doc.layers = self._extract_layers()
        doc.lines = self._extract_lines()
        doc.blocks = self._extract_blocks()
        doc.dimensions = self._extract_dimensions()
        doc.bounding_box = self._calculate_bounding_box(doc.lines)
        
        # Update stats
        doc.total_entities = sum(layer.entity_count for layer in doc.layers)
        doc.parsed_entities = len(doc.lines) + len(doc.blocks) + len(doc.dimensions)
        
        logger.info(
            f"Parsed {doc.parsed_entities} entities from {len(doc.layers)} layers"
        )
        
        return doc
    
    def _convert_dwg_to_dxf(self, dwg_path: Path) -> Optional[Path]:
        """
        Convert DWG to DXF using ODA File Converter.
        
        Returns path to converted DXF or None if conversion fails.
        """
        # Check for ODA File Converter (handles versioned folder names)
        oda_exe = None
        
        # Check standard paths
        oda_base_paths = [
            r"C:\Program Files\ODA",
            r"C:\Program Files (x86)\ODA",
        ]
        
        for base_path in oda_base_paths:
            if os.path.exists(base_path):
                # Look for ODAFileConverter folder (may have version suffix)
                for folder in os.listdir(base_path):
                    if folder.startswith("ODAFileConverter"):
                        exe_path = os.path.join(base_path, folder, "ODAFileConverter.exe")
                        if os.path.exists(exe_path):
                            oda_exe = exe_path
                            break
            if oda_exe:
                break
        
        if not oda_exe:
            logger.warning("ODA File Converter not found")
            return None
        
        # Create output directory
        output_dir = dwg_path.parent / "converted"
        output_dir.mkdir(exist_ok=True)
        
        # Convert using ODA
        import subprocess
        
        try:
            result = subprocess.run([
                oda_exe,
                str(dwg_path.parent),  # Input folder
                str(output_dir),  # Output folder
                "ACAD2018",  # Output version
                "DXF",  # Output format
                "0",  # Recursive
                "1",  # Audit
                dwg_path.name,  # Input file pattern
            ], capture_output=True, timeout=60)
            
            if result.returncode == 0:
                dxf_file = output_dir / dwg_path.with_suffix(".dxf").name
                if dxf_file.exists():
                    return dxf_file
        except Exception as e:
            logger.error(f"DWG conversion failed: {e}")
        
        return None
    
    def _extract_layers(self) -> list[CADLayer]:
        """Extract all layers from the document."""
        layers = []
        
        if not self._doc:
            return layers
        
        msp = self._doc.modelspace()
        
        # Count entities per layer
        layer_counts: dict[str, int] = {}
        for entity in msp:
            layer_name = entity.dxf.layer
            layer_counts[layer_name] = layer_counts.get(layer_name, 0) + 1
        
        # Get layer definitions
        for layer in self._doc.layers:
            layers.append(CADLayer(
                name=layer.dxf.name,
                color=layer.dxf.color,
                is_visible=layer.is_on(),
                is_frozen=layer.is_frozen(),
                entity_count=layer_counts.get(layer.dxf.name, 0),
            ))
        
        return layers
    
    def _extract_lines(self) -> list[CADLine]:
        """Extract all line geometry from the document."""
        lines = []
        
        if not self._doc:
            return lines
        
        msp = self._doc.modelspace()
        
        for entity in msp:
            extracted = self._entity_to_lines(entity)
            lines.extend(extracted)
        
        return lines
    
    def _entity_to_lines(self, entity: DXFEntity) -> list[CADLine]:
        """Convert a DXF entity to CADLine objects."""
        lines = []
        
        try:
            if isinstance(entity, Line):
                lines.append(CADLine(
                    id=str(uuid.uuid4())[:8],
                    start_point=Point2D(entity.dxf.start.x, entity.dxf.start.y),
                    end_point=Point2D(entity.dxf.end.x, entity.dxf.end.y),
                    layer=entity.dxf.layer,
                    color=entity.dxf.color if hasattr(entity.dxf, 'color') else 256,
                ))
            
            elif isinstance(entity, LWPolyline):
                points = list(entity.get_points())
                for i in range(len(points) - 1):
                    lines.append(CADLine(
                        id=str(uuid.uuid4())[:8],
                        start_point=Point2D(points[i][0], points[i][1]),
                        end_point=Point2D(points[i + 1][0], points[i + 1][1]),
                        layer=entity.dxf.layer,
                        color=entity.dxf.color if hasattr(entity.dxf, 'color') else 256,
                    ))
                
                # Close polyline if needed
                if entity.closed and len(points) > 2:
                    lines.append(CADLine(
                        id=str(uuid.uuid4())[:8],
                        start_point=Point2D(points[-1][0], points[-1][1]),
                        end_point=Point2D(points[0][0], points[0][1]),
                        layer=entity.dxf.layer,
                        color=entity.dxf.color if hasattr(entity.dxf, 'color') else 256,
                    ))
            
            elif isinstance(entity, Polyline):
                vertices = list(entity.vertices)
                for i in range(len(vertices) - 1):
                    v1, v2 = vertices[i], vertices[i + 1]
                    lines.append(CADLine(
                        id=str(uuid.uuid4())[:8],
                        start_point=Point2D(v1.dxf.location.x, v1.dxf.location.y),
                        end_point=Point2D(v2.dxf.location.x, v2.dxf.location.y),
                        layer=entity.dxf.layer,
                        color=entity.dxf.color if hasattr(entity.dxf, 'color') else 256,
                    ))
        
        except Exception as e:
            logger.debug(f"Failed to extract lines from entity: {e}")
        
        return lines
    
    def _extract_blocks(self) -> list[CADBlock]:
        """Extract all block insertions from the document."""
        blocks = []
        
        if not self._doc:
            return blocks
        
        msp = self._doc.modelspace()
        
        for entity in msp:
            if isinstance(entity, Insert):
                try:
                    # Extract attributes
                    attrs = {}
                    if entity.has_attrib:
                        for attrib in entity.attribs:
                            attrs[attrib.dxf.tag] = attrib.dxf.text
                    
                    blocks.append(CADBlock(
                        name=entity.dxf.name,
                        insertion_point=Point2D(
                            entity.dxf.insert.x,
                            entity.dxf.insert.y
                        ),
                        rotation=entity.dxf.rotation if hasattr(entity.dxf, 'rotation') else 0.0,
                        scale_x=entity.dxf.xscale if hasattr(entity.dxf, 'xscale') else 1.0,
                        scale_y=entity.dxf.yscale if hasattr(entity.dxf, 'yscale') else 1.0,
                        attributes=attrs,
                        layer=entity.dxf.layer,
                    ))
                except Exception as e:
                    logger.debug(f"Failed to extract block: {e}")
        
        return blocks
    
    def _extract_dimensions(self) -> list[CADDimension]:
        """Extract all dimension annotations from the document."""
        dimensions = []
        
        if not self._doc:
            return dimensions
        
        msp = self._doc.modelspace()
        
        for entity in msp:
            if isinstance(entity, Dimension):
                try:
                    dim_type = "linear"
                    if hasattr(entity.dxf, 'dimtype'):
                        dim_type_code = entity.dxf.dimtype
                        if dim_type_code == 0:
                            dim_type = "linear"
                        elif dim_type_code == 1:
                            dim_type = "aligned"
                        elif dim_type_code == 2:
                            dim_type = "angular"
                        elif dim_type_code == 4:
                            dim_type = "radial"
                    
                    # Get dimension points
                    defpoint = entity.dxf.defpoint if hasattr(entity.dxf, 'defpoint') else None
                    defpoint2 = entity.dxf.defpoint2 if hasattr(entity.dxf, 'defpoint2') else None
                    
                    if defpoint and defpoint2:
                        start = Point2D(defpoint.x, defpoint.y)
                        end = Point2D(defpoint2.x, defpoint2.y)
                        value = start.distance_to(end)
                        
                        dimensions.append(CADDimension(
                            id=str(uuid.uuid4())[:8],
                            dimension_type=dim_type,
                            value=value,
                            text=entity.dxf.text if hasattr(entity.dxf, 'text') else str(round(value)),
                            start_point=start,
                            end_point=end,
                            layer=entity.dxf.layer,
                        ))
                
                except Exception as e:
                    logger.debug(f"Failed to extract dimension: {e}")
        
        return dimensions
    
    def _calculate_bounding_box(self, lines: list[CADLine]) -> Optional[BoundingBox]:
        """Calculate bounding box from all lines."""
        if not lines:
            return None
        
        all_x = []
        all_y = []
        
        for line in lines:
            all_x.extend([line.start_point.x, line.end_point.x])
            all_y.extend([line.start_point.y, line.end_point.y])
        
        return BoundingBox(
            min_point=Point2D(min(all_x), min(all_y)),
            max_point=Point2D(max(all_x), max(all_y)),
        )
