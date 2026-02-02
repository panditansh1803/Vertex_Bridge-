"""
Pipeline Guard - Dependency Enforcement Module

This module enforces STRICT dependencies between pipeline stages.
NO module may proceed if required data is missing.

Fail-Loud Behavior:
- Stop execution immediately
- Report which dependency failed
- State what data is missing
- Suggest user action
"""

import logging
from dataclasses import dataclass
from typing import Optional, Any

from .models.analysis_result import UnifiedAnalysisResult, ConfidenceLevel, DataSource

logger = logging.getLogger(__name__)


# =============================================================================
# PIPELINE ERRORS
# =============================================================================

@dataclass
class PipelineDependencyError(Exception):
    """
    Raised when a pipeline dependency is not met.
    
    This error MUST be caught at the UI layer and displayed to the user
    with clear instructions on how to proceed.
    """
    dependency_name: str
    failure_reason: str
    user_action: str
    missing_fields: list[str] = None
    
    def __post_init__(self):
        if self.missing_fields is None:
            self.missing_fields = []
        super().__init__(self.failure_reason)
    
    def __str__(self):
        return f"[{self.dependency_name}] {self.failure_reason}"
    
    def to_ui_message(self) -> dict:
        """Convert to UI-displayable format."""
        return {
            "type": "error",
            "title": f"🔴 {self.dependency_name}",
            "message": self.failure_reason,
            "action": self.user_action,
            "missing": self.missing_fields,
        }


class ConfidenceInsufficientError(PipelineDependencyError):
    """Raised when confidence level is too low for requested operation."""
    
    def __init__(self, required: ConfidenceLevel, actual: ConfidenceLevel, context: str = ""):
        super().__init__(
            dependency_name="Confidence Insufficient",
            failure_reason=f"Required {required.icon} {required.value.upper()}, "
                          f"got {actual.icon} {actual.value.upper()}. {context}",
            user_action="Provide CAD file (.dwg/.dxf) for verified geometry."
        )
        self.required = required
        self.actual = actual


class BlockedExecutionError(PipelineDependencyError):
    """Raised when execution is blocked due to critical issues."""
    
    def __init__(self, issues: list[str]):
        super().__init__(
            dependency_name="Execution Blocked",
            failure_reason=f"{len(issues)} critical issues prevent execution.",
            user_action="Resolve blocking issues before proceeding.",
            missing_fields=issues
        )


# =============================================================================
# PIPELINE GUARD
# =============================================================================

class PipelineGuard:
    """
    Enforces hard dependencies between pipeline stages.
    
    Usage:
        analysis = PipelineGuard.require_analysis(session_state.analysis)
        PipelineGuard.require_walls(analysis, min_count=1)
        PipelineGuard.require_confidence(analysis, ConfidenceLevel.PARTIAL)
    
    All methods raise PipelineDependencyError if requirements not met.
    """
    
    # =========================================================================
    # ANALYSIS REQUIREMENTS
    # =========================================================================
    
    @staticmethod
    def require_analysis(
        analysis: Optional[UnifiedAnalysisResult],
        context: str = ""
    ) -> UnifiedAnalysisResult:
        """
        GUARD: Block if analysis is missing.
        
        Args:
            analysis: The analysis result to check
            context: Additional context for error message
            
        Returns:
            The validated analysis result
            
        Raises:
            PipelineDependencyError if analysis is None
        """
        if analysis is None:
            logger.error(f"Pipeline blocked: No analysis available. Context: {context}")
            raise PipelineDependencyError(
                dependency_name="Analysis Required",
                failure_reason="No PROJECT_ANALYSIS_RESULT available. " + context,
                user_action="Upload and analyze a CAD (.dwg/.dxf) or PDF file first."
            )
        return analysis
    
    @staticmethod
    def require_complete(
        analysis: UnifiedAnalysisResult,
        context: str = ""
    ) -> UnifiedAnalysisResult:
        """
        GUARD: Block if analysis is incomplete.
        
        Raises:
            PipelineDependencyError if analysis is not complete
        """
        if not analysis.is_complete:
            logger.error(f"Pipeline blocked: Incomplete analysis. Context: {context}")
            raise PipelineDependencyError(
                dependency_name="Complete Analysis Required",
                failure_reason="Analysis is incomplete. " + context,
                user_action="Re-run analysis or provide additional files.",
                missing_fields=analysis.missing_critical
            )
        return analysis
    
    # =========================================================================
    # ELEMENT REQUIREMENTS
    # =========================================================================
    
    @staticmethod
    def require_walls(
        analysis: UnifiedAnalysisResult,
        min_count: int = 1,
        context: str = ""
    ) -> None:
        """
        GUARD: Block if walls are missing.
        
        Raises:
            PipelineDependencyError if insufficient walls
        """
        wall_count = len(analysis.walls)
        if wall_count < min_count:
            logger.error(f"Pipeline blocked: Need {min_count} walls, found {wall_count}")
            raise PipelineDependencyError(
                dependency_name="Walls Required",
                failure_reason=f"Need at least {min_count} wall(s), found {wall_count}. " + context,
                user_action="Upload a CAD file containing wall geometry.",
                missing_fields=["walls"]
            )
    
    @staticmethod
    def require_openings(
        analysis: UnifiedAnalysisResult,
        min_count: int = 1,
        context: str = ""
    ) -> None:
        """
        GUARD: Block if openings are missing.
        
        Raises:
            PipelineDependencyError if insufficient openings
        """
        opening_count = len(analysis.openings)
        if opening_count < min_count:
            logger.error(f"Pipeline blocked: Need {min_count} openings, found {opening_count}")
            raise PipelineDependencyError(
                dependency_name="Openings Required",
                failure_reason=f"Need at least {min_count} opening(s), found {opening_count}. " + context,
                user_action="Upload a CAD file or PDF with door/window schedules.",
                missing_fields=["openings"]
            )
    
    # =========================================================================
    # CONFIDENCE REQUIREMENTS
    # =========================================================================
    
    @staticmethod
    def require_confidence(
        analysis: UnifiedAnalysisResult,
        min_level: ConfidenceLevel,
        context: str = ""
    ) -> None:
        """
        GUARD: Block if confidence is too low.
        
        Args:
            analysis: The analysis to check
            min_level: Minimum acceptable confidence level
            context: Additional context for error message
            
        Raises:
            ConfidenceInsufficientError if confidence too low
        """
        if analysis.overall_confidence < min_level:
            logger.error(
                f"Pipeline blocked: Confidence {analysis.overall_confidence.value} "
                f"< required {min_level.value}"
            )
            raise ConfidenceInsufficientError(
                required=min_level,
                actual=analysis.overall_confidence,
                context=context
            )
    
    @staticmethod
    def require_verified(
        analysis: UnifiedAnalysisResult,
        context: str = ""
    ) -> None:
        """
        GUARD: Block if not VERIFIED confidence.
        
        Use for operations that require authoritative geometry.
        """
        PipelineGuard.require_confidence(
            analysis, 
            ConfidenceLevel.VERIFIED,
            context or "Authoritative execution requires VERIFIED confidence."
        )
    
    @staticmethod
    def require_partial_or_better(
        analysis: UnifiedAnalysisResult,
        context: str = ""
    ) -> None:
        """
        GUARD: Block if UNCERTAIN confidence.
        
        Allows PARTIAL or VERIFIED.
        """
        if analysis.overall_confidence == ConfidenceLevel.UNCERTAIN:
            raise ConfidenceInsufficientError(
                required=ConfidenceLevel.PARTIAL,
                actual=ConfidenceLevel.UNCERTAIN,
                context=context or "Cannot proceed with UNCERTAIN confidence."
            )
    
    # =========================================================================
    # SOURCE REQUIREMENTS
    # =========================================================================
    
    @staticmethod
    def require_cad_source(
        analysis: UnifiedAnalysisResult,
        context: str = ""
    ) -> None:
        """
        GUARD: Block if source is PDF-only.
        
        Use for operations that absolutely require CAD geometry.
        """
        if analysis.source_type == DataSource.PDF:
            logger.error("Pipeline blocked: CAD source required")
            raise PipelineDependencyError(
                dependency_name="CAD File Required",
                failure_reason="This operation requires CAD geometry. PDF-only analysis insufficient. " + context,
                user_action="Upload a CAD file (.dwg or .dxf) for verified geometry."
            )
    
    # =========================================================================
    # BLOCKING ISSUE CHECK
    # =========================================================================
    
    @staticmethod
    def check_blocking_issues(analysis: UnifiedAnalysisResult) -> None:
        """
        GUARD: Block if there are any blocking issues.
        
        Raises:
            BlockedExecutionError if blocking issues exist
        """
        if analysis.blocking_issues:
            logger.error(f"Pipeline blocked: {len(analysis.blocking_issues)} blocking issues")
            raise BlockedExecutionError(analysis.blocking_issues)
    
    # =========================================================================
    # COMPOSITE GUARDS
    # =========================================================================
    
    @staticmethod
    def guard_execution_plan(analysis: Optional[UnifiedAnalysisResult]) -> UnifiedAnalysisResult:
        """
        Combined guard for Execution Plan generation.
        
        Requirements:
        - Analysis must exist
        - Must have at least 1 wall
        - Must have at least PARTIAL confidence
        """
        result = PipelineGuard.require_analysis(analysis, "Execution Plan")
        PipelineGuard.require_walls(result, min_count=1, context="Execution Plan requires walls")
        PipelineGuard.require_partial_or_better(result, "Execution Plan")
        PipelineGuard.check_blocking_issues(result)
        return result
    
    @staticmethod
    def guard_authority_plan(analysis: Optional[UnifiedAnalysisResult]) -> UnifiedAnalysisResult:
        """
        Combined guard for Authority Plan generation.
        
        Requirements:
        - Analysis must exist
        - Must have walls
        - Must have at least PARTIAL confidence for validation
        """
        result = PipelineGuard.require_analysis(analysis, "Authority Plan")
        PipelineGuard.require_walls(result, min_count=1, context="Authority Plan requires walls")
        PipelineGuard.require_partial_or_better(result, "Authority Plan")
        return result
    
    @staticmethod
    def guard_compliance(analysis: Optional[UnifiedAnalysisResult]) -> UnifiedAnalysisResult:
        """
        Combined guard for Compliance evaluation.
        
        Requirements:
        - Analysis must exist
        - Must be complete
        """
        result = PipelineGuard.require_analysis(analysis, "Compliance Check")
        PipelineGuard.require_complete(result, "Compliance requires complete analysis")
        return result
    
    @staticmethod
    def guard_checklist(analysis: Optional[UnifiedAnalysisResult]) -> UnifiedAnalysisResult:
        """
        Combined guard for Checklist generation.
        
        Requirements:
        - Analysis must exist
        - Must have walls for any checklist items
        """
        result = PipelineGuard.require_analysis(analysis, "Checklist")
        PipelineGuard.require_walls(result, min_count=1, context="Checklist requires walls")
        return result
    
    @staticmethod
    def guard_schedule(analysis: Optional[UnifiedAnalysisResult]) -> UnifiedAnalysisResult:
        """
        Combined guard for Schedule generation.
        
        Requirements:
        - Analysis must exist
        """
        return PipelineGuard.require_analysis(analysis, "Schedule Generation")
    
    @staticmethod
    def guard_validation(analysis: Optional[UnifiedAnalysisResult]) -> UnifiedAnalysisResult:
        """
        Combined guard for Validation.
        
        Requirements:
        - Analysis must exist
        """
        return PipelineGuard.require_analysis(analysis, "Validation")


# =============================================================================
# CONFIDENCE PROPAGATION HELPERS
# =============================================================================

def propagate_confidence(
    source_confidence: ConfidenceLevel,
    operation: str = "default"
) -> ConfidenceLevel:
    """
    Propagate confidence through pipeline operations.
    
    Rules:
    - VERIFIED stays VERIFIED if operation is pure
    - PARTIAL stays PARTIAL
    - Any inference -> UNCERTAIN
    - Merge of different levels -> lower of the two
    """
    # For now, confidence is preserved
    # Future: certain operations may degrade confidence
    return source_confidence


def merge_confidence(levels: list[ConfidenceLevel]) -> ConfidenceLevel:
    """
    Merge multiple confidence levels into one.
    
    Rule: Result is the LOWEST of all input levels.
    """
    if not levels:
        return ConfidenceLevel.UNCERTAIN
    
    if ConfidenceLevel.UNCERTAIN in levels:
        return ConfidenceLevel.UNCERTAIN
    if ConfidenceLevel.PARTIAL in levels:
        return ConfidenceLevel.PARTIAL
    return ConfidenceLevel.VERIFIED


def confidence_allows_step(
    confidence: ConfidenceLevel,
    step_type: str = "authoritative"
) -> tuple[bool, str]:
    """
    Check if confidence allows a specific step type.
    
    Returns:
        (allowed, reason) tuple
    """
    if step_type == "authoritative":
        if confidence == ConfidenceLevel.VERIFIED:
            return (True, "Verified - authoritative execution allowed")
        elif confidence == ConfidenceLevel.PARTIAL:
            return (True, "Partial - advisory only, flag for review")
        else:
            return (False, "Uncertain - step blocked, CAD required")
    
    elif step_type == "advisory":
        if confidence in (ConfidenceLevel.VERIFIED, ConfidenceLevel.PARTIAL):
            return (True, "Advisory step allowed")
        else:
            return (False, "Uncertain - even advisory blocked")
    
    return (False, "Unknown step type")
