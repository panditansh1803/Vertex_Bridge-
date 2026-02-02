"""
Unified Analysis Result - Canonical Data Contract

This module defines the SINGLE SOURCE OF TRUTH for all analysis results.
ALL downstream modules (Execution Plan, Authority Plan, Compliance, etc.)
MUST consume from UnifiedAnalysisResult.

NO module may proceed if required data is missing or confidence is insufficient.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Any
from datetime import datetime


# =============================================================================
# CONFIDENCE LEVELS
# =============================================================================

class ConfidenceLevel(Enum):
    """
    Confidence classification for analysis elements.
    
    Downstream behavior:
    - VERIFIED: Full steps, authoritative execution allowed
    - PARTIAL: Advisory only, flagged for review
    - UNCERTAIN: BLOCKED, no steps generated
    """
    VERIFIED = "verified"      # 🟢 From CAD geometry or explicit PDF dimensions
    PARTIAL = "partial"        # 🟡 From PDF visual/schedule, needs verification
    UNCERTAIN = "uncertain"    # 🔴 Inferred, assumed, or missing
    
    def __lt__(self, other):
        order = [ConfidenceLevel.UNCERTAIN, ConfidenceLevel.PARTIAL, ConfidenceLevel.VERIFIED]
        return order.index(self) < order.index(other)
    
    def __le__(self, other):
        return self == other or self < other
    
    @property
    def icon(self) -> str:
        icons = {
            ConfidenceLevel.VERIFIED: "🟢",
            ConfidenceLevel.PARTIAL: "🟡",
            ConfidenceLevel.UNCERTAIN: "🔴",
        }
        return icons.get(self, "⚪")
    
    @property
    def allows_execution(self) -> bool:
        """Whether this confidence level allows authoritative execution."""
        return self in (ConfidenceLevel.VERIFIED, ConfidenceLevel.PARTIAL)
    
    @property
    def is_advisory_only(self) -> bool:
        """Whether steps from this confidence should be advisory only."""
        return self == ConfidenceLevel.PARTIAL


class DataSource(Enum):
    """Source of analysis data."""
    CAD = "cad"           # From .dwg/.dxf file geometry
    PDF = "pdf"           # From PDF visual/schedule extraction
    BOTH = "both"         # Merged from CAD + PDF
    UNKNOWN = "unknown"   # Source not determined


# =============================================================================
# ELEMENT CONFIDENCE TRACKING
# =============================================================================

@dataclass
class ElementConfidence:
    """Confidence metadata for a specific element."""
    element_id: str
    element_type: str  # wall, door, window, structural
    source: DataSource
    confidence: ConfidenceLevel
    is_inferred: bool = False
    is_from_schedule: bool = False
    notes: str = ""


@dataclass
class CategoryConfidence:
    """Aggregate confidence for an element category."""
    category: str
    confidence: ConfidenceLevel
    verified_count: int = 0
    partial_count: int = 0
    uncertain_count: int = 0
    total_count: int = 0
    
    def __post_init__(self):
        self.total_count = self.verified_count + self.partial_count + self.uncertain_count


# =============================================================================
# UNIFIED ANALYSIS RESULT - CANONICAL CONTRACT
# =============================================================================

@dataclass
class UnifiedAnalysisResult:
    """
    CANONICAL ANALYSIS OBJECT
    
    This is the SINGLE SOURCE OF TRUTH for all downstream modules.
    
    Contract:
    - ALL downstream modules consume ONLY from this object
    - NO module may proceed if required fields are missing
    - Confidence levels MUST propagate forward
    - Assumptions are FORBIDDEN unless explicitly marked
    
    Downstream modules:
    - Execution Plan → reads walls, openings, structural
    - Authority Plan → validates execution steps against this
    - Compliance → checks required fields against Vertex rules
    - Checklist → generates tasks from confirmed elements only
    - Schedule → produces schedules from openings with source attribution
    - Validation → validates completeness before any Vertex logic
    """
    
    # =========================================================================
    # SOURCE METADATA
    # =========================================================================
    project_id: str
    project_name: str = ""
    source_type: DataSource = DataSource.UNKNOWN
    
    cad_file: Optional[str] = None
    pdf_file: Optional[str] = None
    
    analyzed_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    # =========================================================================
    # CORE GEOMETRY (from existing ProjectAnalysis)
    # =========================================================================
    # These are the actual element objects
    walls: list = field(default_factory=list)           # List[Wall]
    openings: list = field(default_factory=list)        # List[Opening]
    structural: list = field(default_factory=list)      # List[StructuralElement]
    trusses: list = field(default_factory=list)         # List[Truss]
    floors: list = field(default_factory=list)          # List[Floor]
    
    # =========================================================================
    # CONFIDENCE PER ELEMENT
    # =========================================================================
    wall_confidence: dict[str, ConfidenceLevel] = field(default_factory=dict)
    opening_confidence: dict[str, ConfidenceLevel] = field(default_factory=dict)
    structural_confidence: dict[str, ConfidenceLevel] = field(default_factory=dict)
    
    # =========================================================================
    # CATEGORY CONFIDENCE (aggregate)
    # =========================================================================
    confidence_matrix: dict[str, CategoryConfidence] = field(default_factory=dict)
    
    # =========================================================================
    # PROJECT METADATA (from CAD or PDF)
    # =========================================================================
    wind_rating: str = ""
    ceiling_height: float = 0.0
    floor_to_floor: float = 0.0
    stud_depth: float = 90.0
    bracing_required: bool = False
    
    # =========================================================================
    # EXTRACTION FACTS
    # =========================================================================
    extracted_facts: list[str] = field(default_factory=list)   # What WAS found
    inferred_facts: list[str] = field(default_factory=list)    # What was ASSUMED
    
    # =========================================================================
    # MISSING / UNCERTAIN FIELDS
    # =========================================================================
    missing_critical: list[str] = field(default_factory=list)
    uncertain_elements: list[str] = field(default_factory=list)
    blocking_issues: list[str] = field(default_factory=list)
    
    # =========================================================================
    # VALIDATION STATE
    # =========================================================================
    is_complete: bool = False
    overall_confidence: ConfidenceLevel = ConfidenceLevel.UNCERTAIN
    
    # =========================================================================
    # WARNINGS (from validation)
    # =========================================================================
    warnings: list = field(default_factory=list)  # List[ValidationWarning]
    
    # =========================================================================
    # COMPUTED PROPERTIES
    # =========================================================================
    
    @property
    def has_walls(self) -> bool:
        return len(self.walls) > 0
    
    @property
    def has_openings(self) -> bool:
        return len(self.openings) > 0
    
    @property
    def has_structural(self) -> bool:
        return len(self.structural) > 0
    
    @property
    def wall_count(self) -> int:
        return len(self.walls)
    
    @property
    def opening_count(self) -> int:
        return len(self.openings)
    
    @property
    def door_count(self) -> int:
        return sum(1 for o in self.openings if hasattr(o, 'is_door') and o.is_door)
    
    @property
    def window_count(self) -> int:
        return sum(1 for o in self.openings if hasattr(o, 'is_window') and o.is_window)
    
    @property
    def allows_execution(self) -> bool:
        """Whether this analysis allows downstream execution."""
        return (
            self.overall_confidence.allows_execution and
            len(self.blocking_issues) == 0 and
            self.has_walls
        )
    
    @property
    def requires_cad(self) -> bool:
        """Whether CAD file is required for reliable execution."""
        return self.source_type == DataSource.PDF and self.overall_confidence < ConfidenceLevel.VERIFIED
    
    def get_element_confidence(self, element_id: str) -> ConfidenceLevel:
        """Get confidence for a specific element."""
        if element_id in self.wall_confidence:
            return self.wall_confidence[element_id]
        if element_id in self.opening_confidence:
            return self.opening_confidence[element_id]
        if element_id in self.structural_confidence:
            return self.structural_confidence[element_id]
        return ConfidenceLevel.UNCERTAIN
    
    def get_verified_walls(self) -> list:
        """Get only walls with VERIFIED confidence."""
        return [w for w in self.walls 
                if self.wall_confidence.get(w.id, ConfidenceLevel.UNCERTAIN) == ConfidenceLevel.VERIFIED]
    
    def get_verified_openings(self) -> list:
        """Get only openings with VERIFIED confidence."""
        return [o for o in self.openings 
                if self.opening_confidence.get(o.id, ConfidenceLevel.UNCERTAIN) == ConfidenceLevel.VERIFIED]
    
    def compute_overall_confidence(self) -> None:
        """Compute overall confidence from element confidences."""
        all_levels = list(self.wall_confidence.values()) + \
                     list(self.opening_confidence.values()) + \
                     list(self.structural_confidence.values())
        
        if not all_levels:
            self.overall_confidence = ConfidenceLevel.UNCERTAIN
            return
        
        verified = sum(1 for l in all_levels if l == ConfidenceLevel.VERIFIED)
        partial = sum(1 for l in all_levels if l == ConfidenceLevel.PARTIAL)
        uncertain = sum(1 for l in all_levels if l == ConfidenceLevel.UNCERTAIN)
        total = len(all_levels)
        
        # Compute aggregate
        if verified >= total * 0.7:
            self.overall_confidence = ConfidenceLevel.VERIFIED
        elif (verified + partial) >= total * 0.5:
            self.overall_confidence = ConfidenceLevel.PARTIAL
        else:
            self.overall_confidence = ConfidenceLevel.UNCERTAIN
        
        # Update confidence matrix
        self.confidence_matrix["walls"] = CategoryConfidence(
            category="walls",
            confidence=self._category_confidence(self.wall_confidence),
            verified_count=sum(1 for c in self.wall_confidence.values() if c == ConfidenceLevel.VERIFIED),
            partial_count=sum(1 for c in self.wall_confidence.values() if c == ConfidenceLevel.PARTIAL),
            uncertain_count=sum(1 for c in self.wall_confidence.values() if c == ConfidenceLevel.UNCERTAIN),
        )
        
        self.confidence_matrix["openings"] = CategoryConfidence(
            category="openings",
            confidence=self._category_confidence(self.opening_confidence),
            verified_count=sum(1 for c in self.opening_confidence.values() if c == ConfidenceLevel.VERIFIED),
            partial_count=sum(1 for c in self.opening_confidence.values() if c == ConfidenceLevel.PARTIAL),
            uncertain_count=sum(1 for c in self.opening_confidence.values() if c == ConfidenceLevel.UNCERTAIN),
        )
    
    def _category_confidence(self, conf_dict: dict) -> ConfidenceLevel:
        """Calculate aggregate confidence for a category."""
        if not conf_dict:
            return ConfidenceLevel.UNCERTAIN
        
        levels = list(conf_dict.values())
        verified = sum(1 for l in levels if l == ConfidenceLevel.VERIFIED)
        
        if verified >= len(levels) * 0.7:
            return ConfidenceLevel.VERIFIED
        elif verified + sum(1 for l in levels if l == ConfidenceLevel.PARTIAL) >= len(levels) * 0.5:
            return ConfidenceLevel.PARTIAL
        return ConfidenceLevel.UNCERTAIN


# =============================================================================
# FACTORY FUNCTIONS
# =============================================================================

def from_cad_analysis(project_analysis, cad_file: str = "") -> UnifiedAnalysisResult:
    """
    Create UnifiedAnalysisResult from CAD ProjectAnalysis.
    
    All elements from CAD are marked as VERIFIED confidence.
    """
    result = UnifiedAnalysisResult(
        project_id=getattr(project_analysis, 'project_id', ''),
        project_name=getattr(project_analysis, 'project_name', ''),
        source_type=DataSource.CAD,
        cad_file=cad_file,
    )
    
    # Copy elements
    result.walls = getattr(project_analysis, 'walls', [])
    result.openings = getattr(project_analysis, 'openings', [])
    result.structural = getattr(project_analysis, 'structural_elements', [])
    result.trusses = getattr(project_analysis, 'trusses', [])
    result.floors = getattr(project_analysis, 'floors', [])
    result.warnings = getattr(project_analysis, 'warnings', [])
    
    # Mark all CAD elements as VERIFIED
    for wall in result.walls:
        wall_id = getattr(wall, 'id', str(id(wall)))
        result.wall_confidence[wall_id] = ConfidenceLevel.VERIFIED
        result.extracted_facts.append(f"Wall {wall_id}: CAD geometry verified")
    
    for opening in result.openings:
        opening_id = getattr(opening, 'id', str(id(opening)))
        result.opening_confidence[opening_id] = ConfidenceLevel.VERIFIED
        result.extracted_facts.append(f"Opening {opening_id}: CAD geometry verified")
    
    for struct in result.structural:
        struct_id = getattr(struct, 'id', str(id(struct)))
        result.structural_confidence[struct_id] = ConfidenceLevel.VERIFIED
    
    # Copy metadata
    if hasattr(project_analysis, 'summary') and project_analysis.summary:
        summary = project_analysis.summary
        result.wind_rating = getattr(summary, 'wind_rating', '')
        result.ceiling_height = getattr(summary, 'ceiling_height', 0.0)
        result.stud_depth = getattr(summary, 'stud_depth', 90.0)
    
    result.compute_overall_confidence()
    result.is_complete = result.has_walls
    
    return result


def from_pdf_analysis(pdf_report, pdf_file: str = "") -> UnifiedAnalysisResult:
    """
    Create UnifiedAnalysisResult from PDF visual analysis.
    
    Elements from PDF are marked based on extraction confidence.
    """
    result = UnifiedAnalysisResult(
        project_id=f"pdf_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
        source_type=DataSource.PDF,
        pdf_file=pdf_file,
    )
    
    # PDF analysis provides partial confidence
    # Actual element creation depends on PDF parser output
    if hasattr(pdf_report, 'schedules'):
        for schedule in pdf_report.schedules:
            if hasattr(schedule, 'entry_id'):
                result.opening_confidence[schedule.entry_id] = ConfidenceLevel.PARTIAL
                result.extracted_facts.append(f"Opening {schedule.entry_id}: From PDF schedule")
    
    # Mark what's missing
    if hasattr(pdf_report, 'confidence') and pdf_report.confidence:
        conf = pdf_report.confidence
        if hasattr(conf, 'wall_locations') and str(conf.wall_locations) == "uncertain":
            result.missing_critical.append("Wall geometry not determinable from PDF")
        if hasattr(conf, 'wall_thickness') and str(conf.wall_thickness) == "uncertain":
            result.missing_critical.append("Wall thickness requires CAD verification")
    
    result.compute_overall_confidence()
    
    return result


def merge_cad_pdf(cad_result: UnifiedAnalysisResult, pdf_result: UnifiedAnalysisResult) -> UnifiedAnalysisResult:
    """
    Merge CAD and PDF analysis into single result.
    
    CAD takes precedence for geometry; PDF enhances with schedule data.
    """
    merged = UnifiedAnalysisResult(
        project_id=cad_result.project_id,
        project_name=cad_result.project_name,
        source_type=DataSource.BOTH,
        cad_file=cad_result.cad_file,
        pdf_file=pdf_result.pdf_file,
    )
    
    # Take geometry from CAD
    merged.walls = cad_result.walls
    merged.openings = cad_result.openings
    merged.structural = cad_result.structural
    merged.trusses = cad_result.trusses
    merged.floors = cad_result.floors
    
    # Merge confidence (CAD takes precedence)
    merged.wall_confidence = dict(cad_result.wall_confidence)
    merged.opening_confidence = dict(cad_result.opening_confidence)
    merged.structural_confidence = dict(cad_result.structural_confidence)
    
    # Merge facts
    merged.extracted_facts = cad_result.extracted_facts + pdf_result.extracted_facts
    merged.inferred_facts = cad_result.inferred_facts + pdf_result.inferred_facts
    
    merged.compute_overall_confidence()
    merged.is_complete = merged.has_walls
    
    return merged
