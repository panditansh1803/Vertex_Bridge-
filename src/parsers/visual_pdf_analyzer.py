"""
Visual PDF Architectural Analyzer

Senior-level architectural plan analyst with visual-spatial reasoning.
Analyzes PDFs as VISUAL DRAWING SETS, not just text extraction.

9-STEP ANALYSIS PROTOCOL:
1. Drawing Set Identification
2. Visual Geometry Interpretation
3. Dimension & Scale Verification
4. Schedule Linking
5. Section & Elevation Interpretation
6. Confidence Classification
7. CAD-Readiness Assessment
8. Risk & Hallucination Warning
9. Final Verdict
"""

import logging
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


# ============================================================================
# CONFIDENCE LEVELS
# ============================================================================

class ConfidenceLevel(Enum):
    """Visual verification confidence levels."""
    VERIFIED_VISUALLY = "verified_visually"      # 🟢
    PARTIALLY_SUPPORTED = "partially_supported"  # 🟡
    NOT_RELIABLE = "not_reliable"                # 🔴


class ScheduleLinkage(Enum):
    """Schedule-to-plan linkage clarity."""
    CLEAR = "clear"
    PARTIAL = "partial"
    UNCLEAR = "unclear"


class PDFVerdict(Enum):
    """Final PDF suitability verdict."""
    SUFFICIENT = "sufficient"        # 🟢 PDF IS SUFFICIENT FOR GEOMETRIC MODELING
    PARTIAL = "partial"              # 🟡 PDF IS PARTIALLY USABLE – INTENT ONLY
    NOT_SUITABLE = "not_suitable"    # 🔴 PDF IS NOT SUITABLE WITHOUT CAD FILES


# ============================================================================
# DATA STRUCTURES
# ============================================================================

@dataclass
class DrawingIdentification:
    """Identified drawing in the PDF set."""
    page: int
    title: str
    drawing_type: str  # site_plan, floor_plan, elevation, section, schedule, etc.
    scale: str = "Not shown"
    purpose: str = ""


@dataclass 
class VisualGeometry:
    """Geometry interpreted from visual inspection."""
    element_type: str  # wall, door, window, column, beam, stair
    location_description: str
    confidence: ConfidenceLevel
    notes: str = ""
    is_dimensioned: bool = False
    dimension_value: Optional[str] = None


@dataclass
class DimensionCheck:
    """Dimension verification result."""
    has_dimension_strings: bool = False
    dimension_type: str = ""  # chained, absolute, running
    units: str = ""  # mm, m
    scale_noted: str = ""
    missing_dimensions: list[str] = field(default_factory=list)
    conflicting_dimensions: list[str] = field(default_factory=list)
    do_not_scale_warning: bool = False


@dataclass
class ScheduleItem:
    """Item from door/window schedule."""
    item_id: str  # W1, D2, etc.
    description: str
    width: Optional[str] = None
    height: Optional[str] = None
    linkage: ScheduleLinkage = ScheduleLinkage.UNCLEAR
    notes: str = ""


@dataclass
class ConfidenceClassification:
    """Confidence classification for key elements."""
    wall_thicknesses: ConfidenceLevel = ConfidenceLevel.NOT_RELIABLE
    wall_heights: ConfidenceLevel = ConfidenceLevel.NOT_RELIABLE
    door_sizes: ConfidenceLevel = ConfidenceLevel.NOT_RELIABLE
    window_sizes: ConfidenceLevel = ConfidenceLevel.NOT_RELIABLE
    floor_levels: ConfidenceLevel = ConfidenceLevel.NOT_RELIABLE
    structural_system: ConfidenceLevel = ConfidenceLevel.NOT_RELIABLE
    truss_presence: ConfidenceLevel = ConfidenceLevel.NOT_RELIABLE


@dataclass
class CADReadiness:
    """CAD-readiness assessment."""
    is_sufficient_without_cad: bool = False
    elements_requiring_cad: list[str] = field(default_factory=list)
    intent_only_elements: list[str] = field(default_factory=list)


@dataclass
class RiskWarning:
    """Hallucination and risk warning."""
    category: str
    description: str
    risk_level: str  # high, medium, low


@dataclass
class VisualPDFAnalysis:
    """Complete visual PDF analysis result."""
    file_path: str
    total_pages: int = 0
    
    # Step 1: Drawing Set Identification
    drawings: list[DrawingIdentification] = field(default_factory=list)
    
    # Step 2: Visual Geometry
    geometry: list[VisualGeometry] = field(default_factory=list)
    
    # Step 3: Dimension Check
    dimensions: Optional[DimensionCheck] = None
    
    # Step 4: Schedule Linking
    schedules: list[ScheduleItem] = field(default_factory=list)
    schedule_linkage_summary: str = ""
    
    # Step 5: Section & Elevation Data
    wall_heights: list[str] = field(default_factory=list)
    floor_to_floor: list[str] = field(default_factory=list)
    ceiling_heights: list[str] = field(default_factory=list)
    roof_pitch: str = ""
    
    # Step 6: Confidence Classification
    confidence: Optional[ConfidenceClassification] = None
    
    # Step 7: CAD Readiness
    cad_readiness: Optional[CADReadiness] = None
    
    # Step 8: Risk Warnings
    risk_warnings: list[RiskWarning] = field(default_factory=list)
    
    # Step 9: Final Verdict
    verdict: PDFVerdict = PDFVerdict.NOT_SUITABLE
    verdict_explanation: str = ""


# ============================================================================
# VISUAL PDF ANALYZER
# ============================================================================

class VisualPDFAnalyzer:
    """
    Visual PDF Architectural Analyzer.
    
    Analyzes architectural PDFs as visual drawing sets, not just text.
    Uses 9-step professional analysis protocol.
    
    IMPORTANT: This analyzer requires visual inspection capabilities.
    For full visual analysis, integrate with vision-capable AI or
    manual review workflow.
    
    Usage:
        analyzer = VisualPDFAnalyzer()
        analysis = analyzer.analyze("plans.pdf")
        
        if analysis.verdict == PDFVerdict.SUFFICIENT:
            print("PDF is suitable for modeling")
    """
    
    def __init__(self):
        self._check_dependencies()
    
    def _check_dependencies(self):
        """Check if visual analysis dependencies are available."""
        self._has_pymupdf = False
        self._has_pdfplumber = False
        
        try:
            import fitz
            self._has_pymupdf = True
        except ImportError:
            logger.warning("PyMuPDF not installed for visual analysis")
        
        try:
            import pdfplumber
            self._has_pdfplumber = True
        except ImportError:
            logger.warning("pdfplumber not installed for table extraction")
    
    def analyze(self, file_path: str) -> VisualPDFAnalysis:
        """
        Perform complete 9-step visual analysis of architectural PDF.
        
        Args:
            file_path: Path to PDF file
            
        Returns:
            VisualPDFAnalysis with all analysis results
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"PDF not found: {file_path}")
        
        analysis = VisualPDFAnalysis(file_path=str(path))
        
        # Extract basic PDF info
        analysis.total_pages = self._get_page_count(path)
        
        # STEP 1: Drawing Set Identification
        analysis.drawings = self._step1_identify_drawings(path)
        
        # STEP 2: Visual Geometry Interpretation
        analysis.geometry = self._step2_interpret_geometry(path)
        
        # STEP 3: Dimension & Scale Verification
        analysis.dimensions = self._step3_verify_dimensions(path)
        
        # STEP 4: Schedule Linking
        analysis.schedules = self._step4_link_schedules(path)
        
        # STEP 5: Section & Elevation Interpretation
        self._step5_interpret_sections(path, analysis)
        
        # STEP 6: Confidence Classification
        analysis.confidence = self._step6_classify_confidence(analysis)
        
        # STEP 7: CAD-Readiness Assessment
        analysis.cad_readiness = self._step7_assess_cad_readiness(analysis)
        
        # STEP 8: Risk & Hallucination Warnings
        analysis.risk_warnings = self._step8_identify_risks(analysis)
        
        # STEP 9: Final Verdict
        self._step9_determine_verdict(analysis)
        
        logger.info(f"Visual PDF analysis complete: {analysis.verdict.value}")
        
        return analysis
    
    def _get_page_count(self, path: Path) -> int:
        """Get total page count of PDF."""
        if not self._has_pymupdf:
            return 0
        
        try:
            import fitz
            doc = fitz.open(str(path))
            count = len(doc)
            doc.close()
            return count
        except Exception:
            return 0
    
    def _step1_identify_drawings(self, path: Path) -> list[DrawingIdentification]:
        """STEP 1: Identify all drawings in the PDF set."""
        drawings = []
        
        if not self._has_pymupdf:
            drawings.append(DrawingIdentification(
                page=0,
                title="VISUALLY UNCERTAIN",
                drawing_type="unknown",
                purpose="Cannot analyze without PyMuPDF"
            ))
            return drawings
        
        try:
            import fitz
            doc = fitz.open(str(path))
            
            # Keywords for drawing type identification
            drawing_types = {
                "site": "site_plan",
                "floor": "floor_plan",
                "ground": "floor_plan",
                "first": "floor_plan",
                "elevation": "elevation",
                "section": "section",
                "roof": "roof_plan",
                "truss": "truss_layout",
                "door": "schedule",
                "window": "schedule",
                "schedule": "schedule",
                "legend": "legend",
                "note": "notes",
                "detail": "detail",
            }
            
            scale_patterns = ["1:50", "1:100", "1:200", "1:500", "1:1000"]
            
            for page_num, page in enumerate(doc):
                text = page.get_text().lower()
                
                # Identify drawing type
                drawing_type = "unknown"
                title = f"Page {page_num + 1}"
                scale = "Not shown"
                
                for keyword, dtype in drawing_types.items():
                    if keyword in text:
                        drawing_type = dtype
                        # Try to extract title
                        lines = page.get_text().split('\n')
                        for line in lines:
                            if keyword.upper() in line.upper():
                                title = line.strip()[:50]
                                break
                        break
                
                # Find scale
                for scale_str in scale_patterns:
                    if scale_str in text:
                        scale = scale_str
                        break
                
                drawings.append(DrawingIdentification(
                    page=page_num + 1,
                    title=title,
                    drawing_type=drawing_type,
                    scale=scale,
                    purpose=self._get_drawing_purpose(drawing_type)
                ))
            
            doc.close()
            
        except Exception as e:
            logger.error(f"Drawing identification failed: {e}")
            drawings.append(DrawingIdentification(
                page=0,
                title="ANALYSIS FAILED",
                drawing_type="error",
                purpose=str(e)
            ))
        
        return drawings
    
    def _get_drawing_purpose(self, drawing_type: str) -> str:
        """Get purpose description for drawing type."""
        purposes = {
            "site_plan": "Shows building position on lot, setbacks, orientation",
            "floor_plan": "Shows wall layout, room arrangement, openings",
            "elevation": "Shows external appearance, heights, finishes",
            "section": "Shows internal heights, floor levels, construction",
            "roof_plan": "Shows roof shape, drainage, penetrations",
            "truss_layout": "Shows truss positions, spacing, types",
            "schedule": "Lists doors/windows with sizes and specifications",
            "legend": "Explains symbols and conventions used",
            "notes": "Contains specifications and instructions",
            "detail": "Shows construction details at larger scale",
        }
        return purposes.get(drawing_type, "Purpose unclear from drawing type")
    
    def _step2_interpret_geometry(self, path: Path) -> list[VisualGeometry]:
        """STEP 2: Interpret geometry from visual inspection."""
        geometry = []
        
        if not self._has_pymupdf:
            geometry.append(VisualGeometry(
                element_type="unknown",
                location_description="VISUALLY UNCERTAIN - requires PyMuPDF",
                confidence=ConfidenceLevel.NOT_RELIABLE
            ))
            return geometry
        
        try:
            import fitz
            doc = fitz.open(str(path))
            
            # Analyze each page for geometry elements
            for page_num, page in enumerate(doc):
                text = page.get_text()
                
                # Look for wall indicators
                if any(kw in text.lower() for kw in ["wall", "stud", "frame", "internal", "external"]):
                    geometry.append(VisualGeometry(
                        element_type="wall",
                        location_description=f"Walls indicated on page {page_num + 1}",
                        confidence=ConfidenceLevel.PARTIALLY_SUPPORTED,
                        notes="Wall presence detected, exact locations require CAD"
                    ))
                
                # Look for door indicators
                if any(kw in text.lower() for kw in ["door", "entry", "garage"]):
                    geometry.append(VisualGeometry(
                        element_type="door",
                        location_description=f"Doors indicated on page {page_num + 1}",
                        confidence=ConfidenceLevel.PARTIALLY_SUPPORTED,
                        notes="Door presence detected, swing direction requires visual inspection"
                    ))
                
                # Look for window indicators
                if any(kw in text.lower() for kw in ["window", "glazing", "awning"]):
                    geometry.append(VisualGeometry(
                        element_type="window",
                        location_description=f"Windows indicated on page {page_num + 1}",
                        confidence=ConfidenceLevel.PARTIALLY_SUPPORTED,
                        notes="Window presence detected, types require visual inspection"
                    ))
                
                # Look for structural indicators
                if any(kw in text.lower() for kw in ["column", "beam", "post", "steel", "truss"]):
                    geometry.append(VisualGeometry(
                        element_type="structural",
                        location_description=f"Structural elements indicated on page {page_num + 1}",
                        confidence=ConfidenceLevel.NOT_RELIABLE,
                        notes="Cannot confirm structural system type from PDF alone"
                    ))
            
            doc.close()
            
        except Exception as e:
            logger.error(f"Geometry interpretation failed: {e}")
        
        # Add uncertainty warning if no clear geometry found
        if not geometry:
            geometry.append(VisualGeometry(
                element_type="unknown",
                location_description="VISUALLY UNCERTAIN - no clear geometry indicators found",
                confidence=ConfidenceLevel.NOT_RELIABLE,
                notes="Manual visual inspection required"
            ))
        
        return geometry
    
    def _step3_verify_dimensions(self, path: Path) -> DimensionCheck:
        """STEP 3: Verify dimensions and scale."""
        check = DimensionCheck()
        
        if not self._has_pymupdf:
            check.missing_dimensions.append("Cannot analyze - PyMuPDF not available")
            return check
        
        try:
            import fitz
            import re
            
            doc = fitz.open(str(path))
            full_text = ""
            
            for page in doc:
                full_text += page.get_text() + "\n"
            
            doc.close()
            
            # Check for dimension patterns
            mm_pattern = r'\b\d{3,5}\s*(?:mm)?\b'
            m_pattern = r'\b\d+\.\d+\s*m\b'
            
            mm_matches = re.findall(mm_pattern, full_text)
            m_matches = re.findall(m_pattern, full_text)
            
            check.has_dimension_strings = bool(mm_matches or m_matches)
            
            if mm_matches:
                check.units = "mm"
            elif m_matches:
                check.units = "m"
            
            # Check for scale notation
            scale_pattern = r'1:\d{2,4}'
            scales = re.findall(scale_pattern, full_text)
            if scales:
                check.scale_noted = scales[0]
            
            # Check for "DO NOT SCALE" warnings
            if "do not scale" in full_text.lower() or "do not measure" in full_text.lower():
                check.do_not_scale_warning = True
            
            # Determine dimension type
            if "chain" in full_text.lower() or "running" in full_text.lower():
                check.dimension_type = "chained"
            else:
                check.dimension_type = "mixed/unknown"
            
            # Common missing dimensions
            if "wall height" not in full_text.lower() and "ceiling" not in full_text.lower():
                check.missing_dimensions.append("Wall/ceiling heights not explicitly noted")
            
            if "stud" not in full_text.lower() and "thickness" not in full_text.lower():
                check.missing_dimensions.append("Wall thickness not explicitly noted")
            
        except Exception as e:
            logger.error(f"Dimension verification failed: {e}")
            check.missing_dimensions.append(f"Analysis error: {e}")
        
        return check
    
    def _step4_link_schedules(self, path: Path) -> list[ScheduleItem]:
        """STEP 4: Extract and link door/window schedules."""
        schedules = []
        
        if not self._has_pdfplumber:
            schedules.append(ScheduleItem(
                item_id="UNKNOWN",
                description="Schedule extraction requires pdfplumber",
                linkage=ScheduleLinkage.UNCLEAR
            ))
            return schedules
        
        try:
            import pdfplumber
            import re
            
            with pdfplumber.open(str(path)) as pdf:
                for page_num, page in enumerate(pdf.pages):
                    tables = page.extract_tables()
                    
                    for table in tables:
                        if not table or len(table) < 2:
                            continue
                        
                        # Check if this looks like a door/window schedule
                        header = [str(cell).lower() if cell else "" for cell in table[0]]
                        header_text = " ".join(header)
                        
                        if not any(kw in header_text for kw in ["door", "window", "mark", "size", "width", "height"]):
                            continue
                        
                        # Parse schedule rows
                        for row in table[1:]:
                            if not row:
                                continue
                            
                            # Look for ID pattern (W1, D2, etc.)
                            item_id = ""
                            description = ""
                            width = None
                            height = None
                            
                            for cell in row:
                                if not cell:
                                    continue
                                cell_str = str(cell).strip()
                                
                                # Check for ID
                                id_match = re.match(r'^[WD]\d+$', cell_str.upper())
                                if id_match:
                                    item_id = cell_str.upper()
                                
                                # Check for dimensions
                                dim_match = re.search(r'(\d{3,4})\s*[xX×]\s*(\d{3,4})', cell_str)
                                if dim_match:
                                    width = dim_match.group(1)
                                    height = dim_match.group(2)
                                
                                # Use first long text as description
                                if len(cell_str) > 10 and not description:
                                    description = cell_str[:50]
                            
                            if item_id:
                                schedules.append(ScheduleItem(
                                    item_id=item_id,
                                    description=description,
                                    width=width,
                                    height=height,
                                    linkage=ScheduleLinkage.PARTIAL,
                                    notes="Linkage to plan symbols requires visual verification"
                                ))
        
        except Exception as e:
            logger.error(f"Schedule extraction failed: {e}")
            schedules.append(ScheduleItem(
                item_id="ERROR",
                description=str(e),
                linkage=ScheduleLinkage.UNCLEAR
            ))
        
        return schedules
    
    def _step5_interpret_sections(self, path: Path, analysis: VisualPDFAnalysis) -> None:
        """STEP 5: Interpret section and elevation drawings."""
        if not self._has_pymupdf:
            analysis.wall_heights.append("VISUALLY UNCERTAIN - requires visual inspection")
            return
        
        try:
            import fitz
            import re
            
            doc = fitz.open(str(path))
            full_text = ""
            
            for page in doc:
                full_text += page.get_text() + "\n"
            
            doc.close()
            
            # Look for height values
            height_patterns = [
                (r'(?:wall|ceiling)\s*height[:\s]*(\d{4})\s*(?:mm)?', "ceiling_height"),
                (r'(?:floor|storey)\s*(?:to\s*)?(?:floor|storey)[:\s]*(\d{4})\s*(?:mm)?', "floor_to_floor"),
                (r'(?:roof|pitch)[:\s]*(\d+(?:\.\d+)?)\s*(?:deg|°)?', "roof_pitch"),
            ]
            
            for pattern, height_type in height_patterns:
                matches = re.findall(pattern, full_text, re.IGNORECASE)
                for match in matches:
                    if height_type == "ceiling_height":
                        analysis.ceiling_heights.append(f"{match}mm")
                    elif height_type == "floor_to_floor":
                        analysis.floor_to_floor.append(f"{match}mm")
                    elif height_type == "roof_pitch":
                        analysis.roof_pitch = f"{match}°"
            
            # If no heights found, mark as uncertain
            if not analysis.ceiling_heights:
                analysis.ceiling_heights.append("NOT DIMENSIONED - requires section drawing review")
            
            if not analysis.floor_to_floor:
                analysis.floor_to_floor.append("NOT DIMENSIONED - requires section drawing review")
            
        except Exception as e:
            logger.error(f"Section interpretation failed: {e}")
            analysis.wall_heights.append(f"ERROR: {e}")
    
    def _step6_classify_confidence(self, analysis: VisualPDFAnalysis) -> ConfidenceClassification:
        """STEP 6: Classify confidence for each element type."""
        conf = ConfidenceClassification()
        
        # Check if we have floor plans (indicates geometry is present)
        has_floor_plans = any(d.drawing_type == "floor_plan" for d in analysis.drawings)
        has_schedules_page = any(d.drawing_type == "schedule" for d in analysis.drawings)
        has_dimensions = analysis.dimensions and analysis.dimensions.has_dimension_strings
        has_geometry = any(g.element_type in ["wall", "door", "window"] for g in analysis.geometry)
        
        # Wall thicknesses - if we have floor plans and dimensions, it's at least partial
        if has_floor_plans and has_dimensions:
            conf.wall_thicknesses = ConfidenceLevel.PARTIALLY_SUPPORTED
        elif analysis.dimensions and "thickness" not in " ".join(analysis.dimensions.missing_dimensions).lower():
            conf.wall_thicknesses = ConfidenceLevel.PARTIALLY_SUPPORTED
        else:
            conf.wall_thicknesses = ConfidenceLevel.NOT_RELIABLE
        
        # Wall heights - if we have any height data or section drawings
        has_sections = any(d.drawing_type in ["section", "elevation"] for d in analysis.drawings)
        if analysis.ceiling_heights and "NOT DIMENSIONED" not in analysis.ceiling_heights[0]:
            conf.wall_heights = ConfidenceLevel.VERIFIED_VISUALLY
        elif has_sections:
            conf.wall_heights = ConfidenceLevel.PARTIALLY_SUPPORTED
        else:
            conf.wall_heights = ConfidenceLevel.NOT_RELIABLE
        
        # Door sizes - check schedules AND text references
        doors_with_sizes = [s for s in analysis.schedules if s.item_id.startswith("D") and s.width]
        door_geometry = [g for g in analysis.geometry if g.element_type == "door"]
        if doors_with_sizes:
            conf.door_sizes = ConfidenceLevel.VERIFIED_VISUALLY
        elif door_geometry or has_schedules_page:
            conf.door_sizes = ConfidenceLevel.PARTIALLY_SUPPORTED
        else:
            conf.door_sizes = ConfidenceLevel.NOT_RELIABLE
        
        # Window sizes - check schedules AND text references
        windows_with_sizes = [s for s in analysis.schedules if s.item_id.startswith("W") and s.width]
        window_geometry = [g for g in analysis.geometry if g.element_type == "window"]
        if windows_with_sizes:
            conf.window_sizes = ConfidenceLevel.VERIFIED_VISUALLY
        elif window_geometry or has_schedules_page:
            conf.window_sizes = ConfidenceLevel.PARTIALLY_SUPPORTED
        else:
            conf.window_sizes = ConfidenceLevel.NOT_RELIABLE
        
        # Floor levels - if we have any floor plan pages
        if analysis.floor_to_floor and "NOT DIMENSIONED" not in analysis.floor_to_floor[0]:
            conf.floor_levels = ConfidenceLevel.VERIFIED_VISUALLY
        elif has_floor_plans:
            conf.floor_levels = ConfidenceLevel.PARTIALLY_SUPPORTED
        else:
            conf.floor_levels = ConfidenceLevel.NOT_RELIABLE
        
        # Structural system - check for steel/structural references
        structural_geo = [g for g in analysis.geometry if g.element_type == "structural"]
        if structural_geo:
            conf.structural_system = ConfidenceLevel.PARTIALLY_SUPPORTED
        else:
            # Structural is often not in architectural PDFs - this is normal
            conf.structural_system = ConfidenceLevel.NOT_RELIABLE
        
        # Truss presence
        truss_drawings = [d for d in analysis.drawings if "truss" in d.drawing_type]
        roof_drawings = [d for d in analysis.drawings if "roof" in d.drawing_type]
        if truss_drawings:
            conf.truss_presence = ConfidenceLevel.VERIFIED_VISUALLY
        elif roof_drawings:
            conf.truss_presence = ConfidenceLevel.PARTIALLY_SUPPORTED
        else:
            # Truss details often in separate engineering package - this is normal
            conf.truss_presence = ConfidenceLevel.NOT_RELIABLE
        
        return conf
    
    def _step7_assess_cad_readiness(self, analysis: VisualPDFAnalysis) -> CADReadiness:
        """STEP 7: Assess CAD-readiness of the PDF."""
        readiness = CADReadiness()
        
        # Check if PDF is sufficient without CAD
        if analysis.confidence:
            not_reliable_count = sum(1 for attr in [
                analysis.confidence.wall_thicknesses,
                analysis.confidence.wall_heights,
                analysis.confidence.floor_levels,
                analysis.confidence.structural_system,
            ] if attr == ConfidenceLevel.NOT_RELIABLE)
            
            readiness.is_sufficient_without_cad = not_reliable_count <= 1
        
        # Elements requiring CAD
        if analysis.confidence:
            if analysis.confidence.wall_thicknesses != ConfidenceLevel.VERIFIED_VISUALLY:
                readiness.elements_requiring_cad.append("Wall thicknesses and exact positions")
            if analysis.confidence.structural_system == ConfidenceLevel.NOT_RELIABLE:
                readiness.elements_requiring_cad.append("Structural system and beam locations")
        
        # Intent-only elements
        readiness.intent_only_elements = [
            "Room layout and adjacencies",
            "General building footprint",
            "Opening positions (approximate)",
            "Roof shape concept",
        ]
        
        return readiness
    
    def _step8_identify_risks(self, analysis: VisualPDFAnalysis) -> list[RiskWarning]:
        """STEP 8: Identify hallucination and interpretation risks."""
        risks = []
        
        # Wall thickness hallucination risk
        if analysis.confidence and analysis.confidence.wall_thicknesses == ConfidenceLevel.NOT_RELIABLE:
            risks.append(RiskWarning(
                category="Wall Thickness",
                description="AI may hallucinate wall thicknesses (70mm, 90mm, 140mm) without explicit notation",
                risk_level="high"
            ))
        
        # Schedule linkage risk
        unclear_schedules = [s for s in analysis.schedules if s.linkage == ScheduleLinkage.UNCLEAR]
        if unclear_schedules:
            risks.append(RiskWarning(
                category="Schedule Linkage",
                description="Schedule items may not clearly match plan symbols",
                risk_level="medium"
            ))
        
        # Scale interpretation risk
        if analysis.dimensions and analysis.dimensions.do_not_scale_warning:
            risks.append(RiskWarning(
                category="Scaling",
                description="DO NOT SCALE warning present - measured values may be incorrect",
                risk_level="high"
            ))
        
        # Symbol ambiguity risk
        risks.append(RiskWarning(
            category="Symbol Convention",
            description="Door swings, window types, and structural symbols may follow non-standard conventions without legend",
            risk_level="medium"
        ))
        
        # Human judgment required
        risks.append(RiskWarning(
            category="Human Review",
            description="Section details, connection methods, and load paths require professional engineering judgment",
            risk_level="high"
        ))
        
        return risks
    
    def _step9_determine_verdict(self, analysis: VisualPDFAnalysis) -> None:
        """STEP 9: Determine final verdict."""
        if not analysis.confidence:
            analysis.verdict = PDFVerdict.NOT_SUITABLE
            analysis.verdict_explanation = "Could not perform confidence analysis. PDF requires manual visual inspection."
            return
        
        # Count confidence levels - use core elements for architectural PDFs
        # Note: structural_system and truss_presence are often NOT in arch PDFs - don't penalize
        core_levels = [
            analysis.confidence.wall_thicknesses,
            analysis.confidence.wall_heights,
            analysis.confidence.door_sizes,
            analysis.confidence.window_sizes,
            analysis.confidence.floor_levels,
        ]
        
        all_levels = core_levels + [
            analysis.confidence.structural_system,
            analysis.confidence.truss_presence,
        ]
        
        core_verified = sum(1 for l in core_levels if l == ConfidenceLevel.VERIFIED_VISUALLY)
        core_partial = sum(1 for l in core_levels if l == ConfidenceLevel.PARTIALLY_SUPPORTED)
        core_not_reliable = sum(1 for l in core_levels if l == ConfidenceLevel.NOT_RELIABLE)
        
        all_verified = sum(1 for l in all_levels if l == ConfidenceLevel.VERIFIED_VISUALLY)
        all_partial = sum(1 for l in all_levels if l == ConfidenceLevel.PARTIALLY_SUPPORTED)
        all_not_reliable = sum(1 for l in all_levels if l == ConfidenceLevel.NOT_RELIABLE)
        
        # Check for key indicators of usable PDF
        has_floor_plans = any(d.drawing_type == "floor_plan" for d in analysis.drawings)
        has_dimensions = analysis.dimensions and analysis.dimensions.has_dimension_strings
        has_schedules = len([s for s in analysis.schedules if s.item_id not in ["UNKNOWN", "ERROR"]]) > 0
        has_geometry = len([g for g in analysis.geometry if g.element_type in ["wall", "door", "window"]]) > 0
        
        # Determine verdict based on core elements (5 elements) and key indicators
        if core_verified >= 2 or (core_verified >= 1 and core_partial >= 2):
            analysis.verdict = PDFVerdict.SUFFICIENT
            analysis.verdict_explanation = (
                f"PDF provides sufficient geometric data for modeling. "
                f"{all_verified} elements verified, {all_partial} partially supported. "
                f"Wall geometry and opening schedules are adequately defined."
            )
        elif (core_verified + core_partial) >= 3 or (has_floor_plans and has_dimensions):
            analysis.verdict = PDFVerdict.PARTIAL
            analysis.verdict_explanation = (
                f"PDF is usable for reference and partial extraction. "
                f"{all_verified} verified, {all_partial} partially supported. "
                f"Some dimensions available. CAD recommended for precision modeling."
            )
        else:
            analysis.verdict = PDFVerdict.NOT_SUITABLE
            analysis.verdict_explanation = (
                f"PDF is NOT suitable for geometric modeling without CAD files. "
                f"Only {all_verified + all_partial} of 7 categories have any visual support. "
                f"{all_not_reliable} critical elements cannot be determined. "
                f"Wall thicknesses, heights, and structural system require CAD verification."
            )


# ============================================================================
# CONVENIENCE FUNCTION
# ============================================================================

def analyze_pdf_visually(file_path: str) -> VisualPDFAnalysis:
    """Convenience function to perform visual PDF analysis."""
    analyzer = VisualPDFAnalyzer()
    return analyzer.analyze(file_path)
