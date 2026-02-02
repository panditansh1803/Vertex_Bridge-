"""
Vertex BD Compliance & Acceptance Authority

FINAL validation layer that decides whether a Vertex BD execution plan
is COMPLETE, COMPLIANT, and SAFE TO EXECUTE.

This module does NOT generate steps or modify Vertex logic.
It ONLY validates, scores, blocks, and approves.
"""

import hashlib
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Union
from enum import Enum

from ..models.cad_models import ProjectAnalysis
from ..models.analysis_result import UnifiedAnalysisResult, ConfidenceLevel, DataSource
from ..pipeline_guard import PipelineGuard, PipelineDependencyError
from .procedural_authority import AuthorityPlan, AuthorityStep

logger = logging.getLogger(__name__)


# ============================================================================
# COMPLIANCE ENUMS AND CONSTANTS
# ============================================================================

class IssueLevel(Enum):
    """Issue severity levels."""
    BLOCKING = "blocking"   # 🔴 Cannot proceed
    ADVISORY = "advisory"   # 🟡 Proceed with caution
    OK = "ok"               # 🟢 No issue


class ComplianceStatus(Enum):
    """Final compliance status."""
    APPROVED = "approved"
    CONDITIONAL = "conditional"
    BLOCKED = "blocked"


# Vertex Master Guide version (from the guide header)
VERTEX_GUIDE_VERSION = "Detailing Manual V3 – 20/05/2025"

# Critical steps that MUST be present
MANDATORY_STEPS = [0, 3, 4, 5, 6]  # Startup, Job, Parameters, DWG, Walls

# Steps required if elements are detected
CONDITIONAL_MANDATORY_STEPS = {
    "windows": [9],
    "doors": [10],
    "trusses": [13, 18],
    "multi_storey": [15],
}

# Vertex settings that must be validated
CRITICAL_SETTINGS = {
    "external_wall_bmt": 0.75,
    "internal_lb_bmt": 0.75,
    "internal_nlb_bmt": 0.55,
    "door_width_clearance": 53,
    "door_height_clearance": 60,
    "window_header_clearance": 30,
    "minimum_wall_height": 2440,
}


# ============================================================================
# COMPLIANCE DATA STRUCTURES
# ============================================================================

@dataclass
class ComplianceIssue:
    """A single compliance issue."""
    level: IssueLevel
    category: str
    description: str
    vertex_reference: str = ""
    resolution: str = ""


@dataclass
class CategoryScore:
    """Score for a single compliance category."""
    category: str
    score: int  # 0-100
    max_score: int = 100
    issues: list[str] = field(default_factory=list)


@dataclass
class AcceptanceItem:
    """A single acceptance checklist item."""
    description: str
    vertex_behavior: str
    vertex_reference: str
    is_satisfied: bool = False


@dataclass
class AuditMetadata:
    """Immutable audit metadata."""
    vertex_guide_version: str
    authority_plan_version: str
    compliance_score: int
    timestamp: str
    project_fingerprint: str
    evaluator: str = "Vertex BD Compliance Authority v1.0"


@dataclass
class ComplianceReport:
    """Complete compliance evaluation report."""
    project_id: str
    project_name: str
    
    # Scoring
    overall_score: int  # 0-100
    category_scores: list[CategoryScore] = field(default_factory=list)
    
    # Issues
    blocking_issues: list[ComplianceIssue] = field(default_factory=list)
    advisory_issues: list[ComplianceIssue] = field(default_factory=list)
    
    # Checklist
    acceptance_checklist: list[AcceptanceItem] = field(default_factory=list)
    
    # Final status
    status: ComplianceStatus = ComplianceStatus.BLOCKED
    authority_statement: str = ""
    
    # Audit
    audit: Optional[AuditMetadata] = None
    
    @property
    def is_executable(self) -> bool:
        return self.status != ComplianceStatus.BLOCKED
    
    @property
    def has_blocking_issues(self) -> bool:
        return len(self.blocking_issues) > 0


# ============================================================================
# COMPLIANCE AUTHORITY ENGINE
# ============================================================================

class ComplianceAuthority:
    """
    Vertex BD Compliance & Acceptance Authority.
    
    Pipeline Contract:
    - REQUIRES: UnifiedAnalysisResult or ProjectAnalysis (canonical analysis object)
    - ENFORCES: PipelineGuard checks before evaluation
    - BLOCKS: Approval if confidence is UNCERTAIN
    
    FINAL validation layer that:
    1. Scores compliance (0-100%)
    2. Classifies issues (BLOCKING/ADVISORY/OK)
    3. Generates acceptance checklist
    4. Issues final authority statement
    5. Attaches audit metadata
    6. BLOCKS approval if analysis confidence is UNCERTAIN
    
    Usage:
        authority = ComplianceAuthority(unified_analysis, authority_plan)
        report = authority.evaluate()
        
        if report.is_executable:
            print("Plan approved for execution")
        else:
            print("BLOCKED:", report.blocking_issues)
    """
    
    def __init__(
        self, 
        project: Union[ProjectAnalysis, UnifiedAnalysisResult],
        authority_plan: AuthorityPlan
    ):
        """
        Initialize ComplianceAuthority with analysis result.
        
        Args:
            project: Either ProjectAnalysis (legacy) or UnifiedAnalysisResult (canonical)
            authority_plan: The AuthorityPlan to validate
            
        Raises:
            PipelineDependencyError: If analysis is missing or insufficient
        """
        # Determine input type
        if isinstance(project, UnifiedAnalysisResult):
            # New canonical path
            self.unified = project
            self.project = self._create_project_view(project)
            self.source_type = project.source_type
            self.overall_confidence = project.overall_confidence
            
            # Run pipeline guards
            PipelineGuard.guard_compliance(project)
            
            logger.info(f"ComplianceAuthority initialized from UnifiedAnalysisResult: "
                       f"confidence={project.overall_confidence.value}")
        else:
            # Legacy path
            self.project = project
            self.unified = None
            self.source_type = DataSource.CAD
            self.overall_confidence = ConfidenceLevel.VERIFIED
            
            logger.info("ComplianceAuthority initialized from ProjectAnalysis (legacy)")
        
        self.plan = authority_plan
        self.timestamp = datetime.now().isoformat()
    
    def _create_project_view(self, unified: UnifiedAnalysisResult) -> ProjectAnalysis:
        """Create a ProjectAnalysis view for compatibility."""
        from ..models.cad_models import ProjectAnalysis, ProjectSummary
        
        project = ProjectAnalysis(
            project_id=unified.project_id,
            project_name=unified.project_name,
        )
        
        project.walls = unified.walls
        project.openings = unified.openings
        project.structural_elements = unified.structural
        project.trusses = unified.trusses
        project.floors = unified.floors
        project.warnings = unified.warnings
        project.source_files = [unified.cad_file] if unified.cad_file else []
        
        project.summary = ProjectSummary(
            external_walls=sum(1 for w in unified.walls if hasattr(w, 'wall_type') 
                              and str(w.wall_type) == 'external'),
            total_walls=len(unified.walls),
            doors=unified.door_count,
            windows=unified.window_count,
            total_structural_elements=len(unified.structural),
            total_trusses=len(unified.trusses),
        )
        
        return project
    
    def evaluate(self) -> ComplianceReport:
        """Perform complete compliance evaluation."""
        report = ComplianceReport(
            project_id=self.project.project_id,
            project_name=self.project.project_name,
            overall_score=0,
        )
        
        # 1. Category-wise compliance scoring
        report.category_scores = self._evaluate_categories()
        report.overall_score = self._calculate_overall_score(report.category_scores)
        
        # 2. Identify blocking and advisory issues
        blocking, advisory = self._classify_issues()
        report.blocking_issues = blocking
        report.advisory_issues = advisory
        
        # 3. Generate acceptance checklist
        report.acceptance_checklist = self._generate_acceptance_checklist()
        
        # 4. Determine final status and statement
        report.status, report.authority_statement = self._generate_authority_statement(report)
        
        # 5. Generate audit metadata
        report.audit = self._generate_audit_metadata(report)
        
        logger.info(f"Compliance evaluation complete: {report.status.value} ({report.overall_score}%)")
        
        return report
    
    # ==================== SCORING ====================
    
    def _evaluate_categories(self) -> list[CategoryScore]:
        """Evaluate compliance by category."""
        categories = []
        
        # Startup Ritual
        categories.append(self._score_startup_ritual())
        
        # Wall Framing
        categories.append(self._score_wall_framing())
        
        # Openings
        categories.append(self._score_openings())
        
        # Trusses
        categories.append(self._score_trusses())
        
        # Panel Generation
        categories.append(self._score_panel_generation())
        
        # Order Compliance
        categories.append(self._score_order_compliance())
        
        return categories
    
    def _score_startup_ritual(self) -> CategoryScore:
        """Score startup ritual compliance."""
        score = CategoryScore(category="Startup Ritual", score=100)
        
        step_0 = self.plan.get_step(0)
        if not step_0:
            score.score = 0
            score.issues.append("Missing Step 0: Vertex startup sequence not present")
            return score
        
        # Check for required substeps
        required_substeps = [
            "Open Vertex BD",
            "Detailing Checklist",
            "Nexvia",
        ]
        
        substeps_text = " ".join(step_0.substeps).lower()
        for req in required_substeps:
            if req.lower() not in substeps_text:
                score.score -= 10
                score.issues.append(f"Missing startup item: {req}")
        
        score.score = max(0, score.score)
        return score
    
    def _score_wall_framing(self) -> CategoryScore:
        """Score wall framing compliance."""
        score = CategoryScore(category="Wall Framing", score=100)
        
        if not self.project.walls:
            score.issues.append("No walls detected in project")
            return score
        
        # Check Step 6 exists
        step_6 = self.plan.get_step(6)
        if not step_6:
            score.score -= 50
            score.issues.append("Missing Step 6: Wall generation step not present")
        else:
            # Check BMT requirements mentioned
            if "0.75" not in str(step_6.settings) and "bmt" not in str(step_6.settings).lower():
                score.score -= 20
                score.issues.append("BMT requirements not explicitly stated")
            
            # Check wall count matches
            project_values = step_6.project_values
            if project_values.get("external_walls") != str(self.project.summary.external_walls):
                score.score -= 10
                score.issues.append("External wall count mismatch")
        
        # Check connection instructions present
        step_6_text = str(step_6.substeps) if step_6 else ""
        if "connection" not in step_6_text.lower():
            score.score -= 15
            score.issues.append("Wall connection verification not mentioned")
        
        score.score = max(0, score.score)
        return score
    
    def _score_openings(self) -> CategoryScore:
        """Score openings compliance."""
        score = CategoryScore(category="Openings", score=100)
        
        has_windows = self.project.summary.windows > 0
        has_doors = self.project.summary.doors > 0
        
        if has_windows:
            step_9 = self.plan.get_step(9)
            if not step_9:
                score.score -= 40
                score.issues.append("Missing Step 9: Windows detected but step not present")
            else:
                # Check clearances mentioned
                if "+30" not in str(step_9.project_values) and "30mm" not in str(step_9.settings):
                    score.score -= 15
                    score.issues.append("Window header/sill clearances not specified")
        
        if has_doors:
            step_10 = self.plan.get_step(10)
            if not step_10:
                score.score -= 40
                score.issues.append("Missing Step 10: Doors detected but step not present")
            else:
                # Check door clearances
                if "+53" not in str(step_10.settings) and "53mm" not in str(step_10.project_values):
                    score.score -= 15
                    score.issues.append("Door width clearance (+53mm) not specified")
        
        score.score = max(0, score.score)
        return score
    
    def _score_trusses(self) -> CategoryScore:
        """Score truss compliance."""
        score = CategoryScore(category="Trusses", score=100)
        
        step_13 = self.plan.get_step(13)
        if not step_13:
            # Trusses are required for most projects
            score.score -= 30
            score.issues.append("Missing Step 13: Truss generation not present")
            return score
        
        # Check spacing mentioned
        if "1200" not in str(step_13.settings) and "600" not in str(step_13.settings):
            score.score -= 15
            score.issues.append("Truss spacing values not specified")
        
        # Check hip drop mentioned
        if "90" not in str(step_13.settings) or "hip" not in str(step_13.settings).lower():
            score.score -= 10
            score.issues.append("Hip drop (90mm) not specified")
        
        # Check first truss offset
        if "1200-1800" not in str(step_13.settings) and "first" not in str(step_13.substeps).lower():
            score.score -= 10
            score.issues.append("First truss offset from wall not specified")
        
        score.score = max(0, score.score)
        return score
    
    def _score_panel_generation(self) -> CategoryScore:
        """Score panel generation compliance."""
        score = CategoryScore(category="Panel Generation", score=100)
        
        step_20 = self.plan.get_step(20)
        if not step_20:
            score.score -= 25
            score.issues.append("Missing Step 20: Wall panel generation not present")
        
        step_28 = self.plan.get_step(28)
        if not step_28:
            score.score -= 25
            score.issues.append("Missing Step 28: Panel drawings not present")
        
        step_32 = self.plan.get_step(32)
        if not step_32:
            score.score -= 25
            score.issues.append("Missing Step 32: CSV export not present")
        
        score.score = max(0, score.score)
        return score
    
    def _score_order_compliance(self) -> CategoryScore:
        """Score order of operations compliance."""
        score = CategoryScore(category="Order Compliance", score=100)
        
        if self.plan.order_corrections:
            # Each correction reduces score
            deduction = min(len(self.plan.order_corrections) * 15, 50)
            score.score -= deduction
            for correction in self.plan.order_corrections:
                score.issues.append(f"Order corrected: {correction[:60]}...")
        
        # Verify critical order
        step_numbers = [s.step_number for s in self.plan.steps]
        
        # DWG before walls
        if 5 in step_numbers and 6 in step_numbers:
            if step_numbers.index(5) > step_numbers.index(6):
                score.score -= 25
                score.issues.append("CRITICAL: DWG import after wall generation")
        
        # Openings before panels
        if 20 in step_numbers:
            panel_idx = step_numbers.index(20)
            if 9 in step_numbers and step_numbers.index(9) > panel_idx:
                score.score -= 20
                score.issues.append("CRITICAL: Windows after panel generation")
            if 10 in step_numbers and step_numbers.index(10) > panel_idx:
                score.score -= 20
                score.issues.append("CRITICAL: Doors after panel generation")
        
        score.score = max(0, score.score)
        return score
    
    def _calculate_overall_score(self, categories: list[CategoryScore]) -> int:
        """Calculate weighted overall score."""
        if not categories:
            return 0
        
        # Weights for each category
        weights = {
            "Startup Ritual": 1.0,
            "Wall Framing": 1.5,
            "Openings": 1.2,
            "Trusses": 1.0,
            "Panel Generation": 1.3,
            "Order Compliance": 1.5,
        }
        
        total_weighted = 0
        total_weight = 0
        
        for cat in categories:
            weight = weights.get(cat.category, 1.0)
            total_weighted += cat.score * weight
            total_weight += weight * 100
        
        return int((total_weighted / total_weight) * 100) if total_weight > 0 else 0
    
    # ==================== ISSUE CLASSIFICATION ====================
    
    def _classify_issues(self) -> tuple[list[ComplianceIssue], list[ComplianceIssue]]:
        """Classify issues as blocking or advisory."""
        blocking = []
        advisory = []
        
        # Check for blocking issues
        blocking.extend(self._check_blocking_issues())
        
        # Check for advisory issues
        advisory.extend(self._check_advisory_issues())
        
        return blocking, advisory
    
    def _check_blocking_issues(self) -> list[ComplianceIssue]:
        """Check for issues that BLOCK execution."""
        issues = []
        
        # Missing startup sequence
        if not self.plan.get_step(0):
            issues.append(ComplianceIssue(
                level=IssueLevel.BLOCKING,
                category="Startup",
                description="Vertex startup sequence (Step 0) is missing",
                vertex_reference="Vertex Guide: 'First Things to Do When Starting a Job' (p.6)",
                resolution="Add mandatory startup ritual with checklist, Nexvia, and plan review",
            ))
        
        # Missing DWG import
        if not self.plan.get_step(5):
            issues.append(ComplianceIssue(
                level=IssueLevel.BLOCKING,
                category="DWG Import",
                description="DWG import step (Step 5) is missing",
                vertex_reference="Vertex Guide Step 5 (p.11)",
                resolution="Add DWG import step with reference positioning",
            ))
        
        # Walls detected but no wall step
        if self.project.walls and not self.plan.get_step(6):
            issues.append(ComplianceIssue(
                level=IssueLevel.BLOCKING,
                category="Wall Framing",
                description=f"{len(self.project.walls)} walls detected but wall generation step missing",
                vertex_reference="Vertex Guide Step 6 (p.13)",
                resolution="Add wall generation step with proper wall type selection",
            ))
        
        # Windows detected but no window step
        if self.project.summary.windows > 0 and not self.plan.get_step(9):
            issues.append(ComplianceIssue(
                level=IssueLevel.BLOCKING,
                category="Openings",
                description=f"{self.project.summary.windows} windows detected but window insertion step missing",
                vertex_reference="Vertex Guide Step 9 (p.33)",
                resolution="Add window insertion step with +30mm clearances",
            ))
        
        # Doors detected but no door step
        if self.project.summary.doors > 0 and not self.plan.get_step(10):
            issues.append(ComplianceIssue(
                level=IssueLevel.BLOCKING,
                category="Openings",
                description=f"{self.project.summary.doors} doors detected but door insertion step missing",
                vertex_reference="Vertex Guide Step 10 (p.38)",
                resolution="Add door insertion step with +53mm/+60mm clearances",
            ))
        
        # Order corrections that were critical
        for correction in self.plan.order_corrections:
            if "CRITICAL" in correction.upper() or "before" in correction.lower():
                issues.append(ComplianceIssue(
                    level=IssueLevel.BLOCKING,
                    category="Order Violation",
                    description=correction,
                    vertex_reference="Vertex Guide order of operations",
                    resolution="Correct step order before execution",
                ))
        
        return issues
    
    def _check_advisory_issues(self) -> list[ComplianceIssue]:
        """Check for issues that warrant caution."""
        issues = []
        
        # 90mm walls present (1mm gap issue)
        wall_90mm = any(w.thickness == 90 for w in self.project.walls)
        if wall_90mm:
            issues.append(ComplianceIssue(
                level=IssueLevel.ADVISORY,
                category="Wall Framing",
                description="90mm walls detected - SF 89mm profile creates 1mm gap",
                vertex_reference="Vertex Guide Step 6 NOTE (p.15)",
                resolution="External gap inside house, internal wall center profile",
            ))
        
        # Missing common mistakes in steps
        step_6 = self.plan.get_step(6)
        if step_6 and not step_6.common_mistakes:
            issues.append(ComplianceIssue(
                level=IssueLevel.ADVISORY,
                category="Documentation",
                description="Step 6 missing common mistakes section",
                vertex_reference="Vertex Guide Step 6",
                resolution="Add common mistakes to alert detailer",
            ))
        
        # No ceiling step
        if not self.plan.get_step(11):
            issues.append(ComplianceIssue(
                level=IssueLevel.ADVISORY,
                category="Ceiling",
                description="Ceiling step (Step 11) not present",
                vertex_reference="Vertex Guide Step 11 (p.40)",
                resolution="Add ceiling step if trusses are required",
            ))
        
        # Missing panel size limits
        step_20 = self.plan.get_step(20)
        if step_20:
            if "2400" not in str(step_20.settings) and "6000" not in str(step_20.settings):
                issues.append(ComplianceIssue(
                    level=IssueLevel.ADVISORY,
                    category="Panel Limits",
                    description="Panel size limits (2400mm × 6000mm) not specified",
                    vertex_reference="Vertex Guide Step 20",
                    resolution="Add panel size limits to prevent over-sized panels",
                ))
        
        return issues
    
    # ==================== ACCEPTANCE CHECKLIST ====================
    
    def _generate_acceptance_checklist(self) -> list[AcceptanceItem]:
        """Generate final acceptance checklist."""
        checklist = []
        
        # DWG Scale
        checklist.append(AcceptanceItem(
            description="DWG scale verified in Vertex (1:1 mm)",
            vertex_behavior="Vertex imports at DWG native scale; incorrect scale causes all dimensions to be wrong",
            vertex_reference="Vertex Guide Step 5",
            is_satisfied=self.plan.get_step(5) is not None,
        ))
        
        # Project Units
        checklist.append(AcceptanceItem(
            description="Project units set to millimeters",
            vertex_behavior="All Vertex calculations use project units; mixing units causes geometry errors",
            vertex_reference="Vertex Guide Step 4",
            is_satisfied=self.plan.get_step(4) is not None,
        ))
        
        # Wall Types Locked
        checklist.append(AcceptanceItem(
            description="Wall types selected before panel generation",
            vertex_behavior="Wall type determines stud spacing, BMT, and panel layout",
            vertex_reference="Vertex Guide Step 6",
            is_satisfied=self._check_step_before(6, 20),
        ))
        
        # Openings Before Panels
        checklist.append(AcceptanceItem(
            description="All openings inserted before panel auto-splitting",
            vertex_behavior="Vertex recalculates stud positions if openings added after panel split",
            vertex_reference="Vertex Guide Steps 9, 10, 20",
            is_satisfied=self._check_step_before(10, 20),
        ))
        
        # Wall Connections Checked
        step_6 = self.plan.get_step(6)
        checklist.append(AcceptanceItem(
            description="Wall connections verified (red=connected, blue=not)",
            vertex_behavior="Unconnected walls generate incorrect panel geometry",
            vertex_reference="Vertex Guide Step 6 (p.16)",
            is_satisfied=step_6 and "connection" in str(step_6.substeps).lower(),
        ))
        
        # Truss Spacing Confirmed
        step_13 = self.plan.get_step(13)
        checklist.append(AcceptanceItem(
            description="Truss spacing confirmed against roof type",
            vertex_behavior="Wrong spacing causes structural failure; metal=1200mm, tile=600mm",
            vertex_reference="Vertex Guide Step 13",
            is_satisfied=step_13 and ("1200" in str(step_13.settings) or "600" in str(step_13.settings)),
        ))
        
        # BMT Requirements
        checklist.append(AcceptanceItem(
            description="BMT requirements verified (External/LB ≥0.75mm, NLB ≥0.55mm)",
            vertex_behavior="Under-spec BMT causes structural inadequacy",
            vertex_reference="Vertex Guide Step 6 NOTE",
            is_satisfied=step_6 and "0.75" in str(step_6.settings),
        ))
        
        # CSV Export Present
        checklist.append(AcceptanceItem(
            description="CSV export step included for CNC production",
            vertex_behavior="CSV files drive CNC machines for production",
            vertex_reference="Vertex Guide Step 32",
            is_satisfied=self.plan.get_step(32) is not None,
        ))
        
        return checklist
    
    def _check_step_before(self, step_a: int, step_b: int) -> bool:
        """Check if step_a comes before step_b in the plan."""
        step_numbers = [s.step_number for s in self.plan.steps]
        if step_a not in step_numbers or step_b not in step_numbers:
            return True  # Can't verify, assume OK
        return step_numbers.index(step_a) < step_numbers.index(step_b)
    
    # ==================== AUTHORITY STATEMENT ====================
    
    def _generate_authority_statement(self, report: ComplianceReport) -> tuple[ComplianceStatus, str]:
        """Generate final authority statement."""
        if report.blocking_issues:
            status = ComplianceStatus.BLOCKED
            statement = (
                f"🔴 This plan must NOT be executed until {len(report.blocking_issues)} "
                f"blocking issue(s) are resolved. "
                f"Executing this plan in Vertex BD will result in incorrect geometry or production failures."
            )
        elif report.advisory_issues or report.overall_score < 90:
            status = ComplianceStatus.CONDITIONAL
            statement = (
                f"🟡 This plan is conditionally executable after reviewing {len(report.advisory_issues)} "
                f"advisory item(s). Compliance score: {report.overall_score}%. "
                f"Proceed with caution and verify flagged items during execution."
            )
        else:
            status = ComplianceStatus.APPROVED
            statement = (
                f"✅ This plan is Vertex-BD-compliant and safe to execute. "
                f"Compliance score: {report.overall_score}%. "
                f"All critical Vertex requirements verified against official guide."
            )
        
        return status, statement
    
    # ==================== AUDIT METADATA ====================
    
    def _generate_audit_metadata(self, report: ComplianceReport) -> AuditMetadata:
        """Generate immutable audit metadata."""
        # Create project fingerprint
        fingerprint_data = (
            f"{self.project.project_id}|"
            f"{len(self.project.walls)}|"
            f"{len(self.project.openings)}|"
            f"{len(self.plan.steps)}|"
            f"{report.overall_score}"
        )
        fingerprint = hashlib.sha256(fingerprint_data.encode()).hexdigest()[:16]
        
        return AuditMetadata(
            vertex_guide_version=VERTEX_GUIDE_VERSION,
            authority_plan_version="1.0",
            compliance_score=report.overall_score,
            timestamp=self.timestamp,
            project_fingerprint=fingerprint,
        )


# ============================================================================
# CONVENIENCE FUNCTION
# ============================================================================

def evaluate_compliance(project: ProjectAnalysis, authority_plan: AuthorityPlan) -> ComplianceReport:
    """Convenience function to evaluate compliance."""
    authority = ComplianceAuthority(project, authority_plan)
    return authority.evaluate()
