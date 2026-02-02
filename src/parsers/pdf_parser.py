"""
PDF Architectural Plan Parser

Extracts structured data from architectural PDF files:
- Door and window schedules
- Dimension annotations
- Room layouts and labels
- Wall specifications
- Structural notes

Uses PyMuPDF for text extraction and pdfplumber for table extraction.
"""

import re
import logging
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional
import tempfile

logger = logging.getLogger(__name__)


# ============================================================================
# DATA STRUCTURES
# ============================================================================

@dataclass
class PDFDimension:
    """A dimension extracted from PDF."""
    value: float  # in mm
    unit: str = "mm"
    label: str = ""
    context: str = ""  # Surrounding text for context
    page: int = 0


@dataclass
class PDFOpening:
    """A door or window from a schedule."""
    opening_id: str  # e.g., "W1", "D2"
    opening_type: str  # "door" or "window"
    width: float  # mm
    height: float  # mm
    sill_height: Optional[float] = None
    location: str = ""
    notes: str = ""
    page: int = 0


@dataclass
class PDFWallSpec:
    """Wall specification from PDF."""
    wall_type: str  # "external", "internal_lb", "internal_nlb"
    thickness: float  # mm
    height: Optional[float] = None
    material: str = ""
    notes: str = ""


@dataclass 
class PDFRoomLabel:
    """Room label extracted from PDF."""
    name: str
    area: Optional[float] = None  # sq meters
    page: int = 0


@dataclass
class PDFExtraction:
    """Complete extraction from a PDF file."""
    file_path: str
    total_pages: int = 0
    
    # Extracted data
    dimensions: list[PDFDimension] = field(default_factory=list)
    openings: list[PDFOpening] = field(default_factory=list)
    wall_specs: list[PDFWallSpec] = field(default_factory=list)
    room_labels: list[PDFRoomLabel] = field(default_factory=list)
    
    # Raw text for reference
    raw_text: str = ""
    
    # Metadata
    wind_rating: str = ""
    roof_pitch: str = ""
    floor_height: Optional[float] = None
    joinery_height: Optional[float] = None
    
    @property
    def has_data(self) -> bool:
        return bool(self.dimensions or self.openings or self.wall_specs)


# ============================================================================
# PDF PARSER
# ============================================================================

class PDFArchitecturalParser:
    """
    Parser for architectural PDF files.
    
    Extracts:
    - Door/window schedules
    - Dimensions
    - Wall specifications
    - Room labels
    - Project metadata (wind rating, heights, etc.)
    
    Usage:
        parser = PDFArchitecturalParser()
        extraction = parser.parse("plans.pdf")
        
        for door in extraction.openings:
            print(f"{door.opening_id}: {door.width}x{door.height}")
    """
    
    def __init__(self):
        self._check_dependencies()
    
    def _check_dependencies(self):
        """Check if required PDF libraries are available."""
        self._has_pymupdf = False
        self._has_pdfplumber = False
        
        try:
            import fitz  # PyMuPDF
            self._has_pymupdf = True
        except ImportError:
            logger.warning("PyMuPDF not installed. Run: pip install pymupdf")
        
        try:
            import pdfplumber
            self._has_pdfplumber = True
        except ImportError:
            logger.warning("pdfplumber not installed. Run: pip install pdfplumber")
    
    def parse(self, file_path: str) -> PDFExtraction:
        """
        Parse a PDF file and extract architectural data.
        
        Args:
            file_path: Path to PDF file
            
        Returns:
            PDFExtraction with all extracted data
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"PDF file not found: {file_path}")
        
        if path.suffix.lower() != ".pdf":
            raise ValueError(f"Not a PDF file: {file_path}")
        
        extraction = PDFExtraction(file_path=str(path))
        
        # Extract text with PyMuPDF
        if self._has_pymupdf:
            extraction = self._extract_with_pymupdf(path, extraction)
        
        # Extract tables with pdfplumber
        if self._has_pdfplumber:
            extraction = self._extract_tables_with_pdfplumber(path, extraction)
        
        # Parse extracted text for structured data
        extraction = self._parse_text_content(extraction)
        
        logger.info(f"PDF extraction complete: {len(extraction.openings)} openings, "
                   f"{len(extraction.dimensions)} dimensions")
        
        return extraction
    
    def _extract_with_pymupdf(self, path: Path, extraction: PDFExtraction) -> PDFExtraction:
        """Extract text using PyMuPDF."""
        try:
            import fitz
            
            doc = fitz.open(str(path))
            extraction.total_pages = len(doc)
            
            all_text = []
            for page_num, page in enumerate(doc):
                text = page.get_text()
                all_text.append(text)
                
                # Extract dimensions from this page
                page_dims = self._extract_dimensions_from_text(text, page_num)
                extraction.dimensions.extend(page_dims)
            
            extraction.raw_text = "\n".join(all_text)
            doc.close()
            
        except Exception as e:
            logger.error(f"PyMuPDF extraction failed: {e}")
        
        return extraction
    
    def _extract_tables_with_pdfplumber(self, path: Path, extraction: PDFExtraction) -> PDFExtraction:
        """Extract tables using pdfplumber."""
        try:
            import pdfplumber
            
            with pdfplumber.open(str(path)) as pdf:
                for page_num, page in enumerate(pdf.pages):
                    tables = page.extract_tables()
                    
                    for table in tables:
                        if not table or len(table) < 2:
                            continue
                        
                        # Try to identify table type
                        header = [str(cell).lower() if cell else "" for cell in table[0]]
                        
                        # Door/Window schedule?
                        if any(kw in " ".join(header) for kw in ["door", "window", "opening", "schedule"]):
                            openings = self._parse_opening_schedule(table, page_num)
                            extraction.openings.extend(openings)
        
        except Exception as e:
            logger.error(f"pdfplumber extraction failed: {e}")
        
        return extraction
    
    def _parse_text_content(self, extraction: PDFExtraction) -> PDFExtraction:
        """Parse raw text for structured data."""
        text = extraction.raw_text
        
        # Extract wind rating
        wind_match = re.search(r'wind\s*(?:rating|category|zone)[\s:]*([NABCD]\d?)', text, re.IGNORECASE)
        if wind_match:
            extraction.wind_rating = wind_match.group(1).upper()
        
        # Extract roof pitch
        pitch_match = re.search(r'(?:roof\s*)?pitch[\s:]*(\d+(?:\.\d+)?)\s*(?:degrees?|°)?', text, re.IGNORECASE)
        if pitch_match:
            extraction.roof_pitch = f"{pitch_match.group(1)}°"
        
        # Extract floor height
        floor_match = re.search(r'(?:floor|ceiling)\s*height[\s:]*(\d{4})\s*(?:mm)?', text, re.IGNORECASE)
        if floor_match:
            extraction.floor_height = float(floor_match.group(1))
        
        # Extract joinery height
        joinery_match = re.search(r'joinery\s*height[\s:]*(\d{4})\s*(?:mm)?', text, re.IGNORECASE)
        if joinery_match:
            extraction.joinery_height = float(joinery_match.group(1))
        
        # Extract opening references from text (W1, D1, etc.)
        if not extraction.openings:
            extraction.openings.extend(self._extract_openings_from_text(text))
        
        # Extract wall specifications
        extraction.wall_specs.extend(self._extract_wall_specs(text))
        
        # Extract room labels
        extraction.room_labels.extend(self._extract_room_labels(text))
        
        return extraction
    
    def _extract_dimensions_from_text(self, text: str, page_num: int) -> list[PDFDimension]:
        """Extract dimension values from text."""
        dimensions = []
        
        # Pattern for dimensions: 2700, 2700mm, 2.7m, 2700 mm, etc.
        patterns = [
            # Standard mm dimensions (2700, 3600, etc.)
            (r'\b(\d{3,5})\s*(?:mm)?\b', "mm"),
            # Meter dimensions (2.7m, 3.6m)
            (r'\b(\d+\.\d+)\s*m\b', "m"),
            # Explicit mm with space
            (r'\b(\d{3,5})\s+mm\b', "mm"),
        ]
        
        for pattern, unit in patterns:
            for match in re.finditer(pattern, text):
                value_str = match.group(1)
                try:
                    value = float(value_str)
                    
                    # Convert to mm if needed
                    if unit == "m":
                        value = value * 1000
                    
                    # Filter out unrealistic values
                    if 100 <= value <= 20000:
                        # Get context (surrounding text)
                        start = max(0, match.start() - 30)
                        end = min(len(text), match.end() + 30)
                        context = text[start:end].strip()
                        
                        dimensions.append(PDFDimension(
                            value=value,
                            unit="mm",
                            context=context,
                            page=page_num,
                        ))
                except ValueError:
                    continue
        
        return dimensions
    
    def _parse_opening_schedule(self, table: list, page_num: int) -> list[PDFOpening]:
        """Parse a door/window schedule table."""
        openings = []
        
        if not table or len(table) < 2:
            return openings
        
        # Parse header
        header = [str(cell).lower().strip() if cell else "" for cell in table[0]]
        
        # Find column indices
        id_col = self._find_column(header, ["id", "ref", "mark", "no", "number"])
        type_col = self._find_column(header, ["type", "description"])
        width_col = self._find_column(header, ["width", "w"])
        height_col = self._find_column(header, ["height", "h"])
        sill_col = self._find_column(header, ["sill", "sill height"])
        location_col = self._find_column(header, ["location", "room", "position"])
        
        # Parse data rows
        for row in table[1:]:
            if not row or len(row) <= max(filter(lambda x: x >= 0, [id_col, width_col, height_col])):
                continue
            
            try:
                opening_id = str(row[id_col]).strip() if id_col >= 0 and row[id_col] else ""
                
                # Parse dimensions
                width = self._parse_dimension(row[width_col] if width_col >= 0 else None)
                height = self._parse_dimension(row[height_col] if height_col >= 0 else None)
                sill = self._parse_dimension(row[sill_col] if sill_col >= 0 else None)
                
                if not opening_id or (width == 0 and height == 0):
                    continue
                
                # Determine type
                opening_type = "window"
                if opening_id.upper().startswith("D"):
                    opening_type = "door"
                elif type_col >= 0 and row[type_col]:
                    type_text = str(row[type_col]).lower()
                    if "door" in type_text:
                        opening_type = "door"
                
                location = str(row[location_col]).strip() if location_col >= 0 and row[location_col] else ""
                
                openings.append(PDFOpening(
                    opening_id=opening_id,
                    opening_type=opening_type,
                    width=width,
                    height=height,
                    sill_height=sill if sill > 0 else None,
                    location=location,
                    page=page_num,
                ))
                
            except (IndexError, ValueError) as e:
                logger.debug(f"Failed to parse row: {e}")
                continue
        
        return openings
    
    def _extract_openings_from_text(self, text: str) -> list[PDFOpening]:
        """Extract opening references from text."""
        openings = []
        
        # Pattern: W1 820x600, D3 920x2040, etc.
        pattern = r'\b([WD])(\d+)\s*[:-]?\s*(\d{3,4})\s*[xX×]\s*(\d{3,4})'
        
        for match in re.finditer(pattern, text):
            prefix = match.group(1)
            number = match.group(2)
            width = float(match.group(3))
            height = float(match.group(4))
            
            opening_type = "window" if prefix.upper() == "W" else "door"
            
            openings.append(PDFOpening(
                opening_id=f"{prefix}{number}",
                opening_type=opening_type,
                width=width,
                height=height,
            ))
        
        return openings
    
    def _extract_wall_specs(self, text: str) -> list[PDFWallSpec]:
        """Extract wall specifications from text."""
        specs = []
        
        # Pattern for wall thickness: 90mm wall, 70mm stud, etc.
        patterns = [
            (r'\b(external|ext)\s*wall[s]?\s*[:-]?\s*(\d{2,3})\s*mm', "external"),
            (r'\b(internal|int)\s*(?:load[- ]?bearing|lb)\s*wall[s]?\s*[:-]?\s*(\d{2,3})\s*mm', "internal_lb"),
            (r'\b(internal|int)\s*(?:non-?load[- ]?bearing|nlb)\s*wall[s]?\s*[:-]?\s*(\d{2,3})\s*mm', "internal_nlb"),
            (r'\b(\d{2,3})\s*mm\s*(external|ext)\s*wall', "external"),
            (r'\b(\d{2,3})\s*mm\s*(internal|int)\s*wall', "internal_nlb"),
        ]
        
        for pattern, wall_type in patterns:
            for match in re.finditer(pattern, text, re.IGNORECASE):
                try:
                    # Find the thickness value
                    groups = match.groups()
                    thickness = None
                    for g in groups:
                        if g and g.isdigit():
                            thickness = float(g)
                            break
                    
                    if thickness and 70 <= thickness <= 200:
                        specs.append(PDFWallSpec(
                            wall_type=wall_type,
                            thickness=thickness,
                        ))
                except ValueError:
                    continue
        
        return specs
    
    def _extract_room_labels(self, text: str) -> list[PDFRoomLabel]:
        """Extract room labels from text."""
        rooms = []
        
        # Common room names
        room_names = [
            "bedroom", "bed", "living", "lounge", "kitchen", "dining",
            "bathroom", "bath", "ensuite", "toilet", "wc", "laundry",
            "garage", "entry", "hallway", "hall", "study", "office",
            "pantry", "rumpus", "family", "alfresco", "porch"
        ]
        
        pattern = r'\b(' + '|'.join(room_names) + r')\s*(\d*)(?:\s*-?\s*(\d+(?:\.\d+)?)\s*(?:m2|sqm|m²))?'
        
        for match in re.finditer(pattern, text, re.IGNORECASE):
            name = match.group(1).title()
            number = match.group(2) or ""
            area_str = match.group(3)
            
            area = float(area_str) if area_str else None
            
            rooms.append(PDFRoomLabel(
                name=f"{name} {number}".strip(),
                area=area,
            ))
        
        return rooms
    
    def _find_column(self, header: list, keywords: list) -> int:
        """Find column index matching keywords."""
        for i, cell in enumerate(header):
            for kw in keywords:
                if kw in cell:
                    return i
        return -1
    
    def _parse_dimension(self, value) -> float:
        """Parse a dimension value from table cell."""
        if not value:
            return 0.0
        
        try:
            # Clean the value
            value_str = str(value).strip()
            
            # Remove units
            value_str = re.sub(r'\s*(mm|m)\s*$', '', value_str, flags=re.IGNORECASE)
            
            # Remove commas
            value_str = value_str.replace(',', '')
            
            return float(value_str)
        except ValueError:
            return 0.0


# ============================================================================
# CONVENIENCE FUNCTION
# ============================================================================

def parse_pdf(file_path: str) -> PDFExtraction:
    """Convenience function to parse a PDF file."""
    parser = PDFArchitecturalParser()
    return parser.parse(file_path)
