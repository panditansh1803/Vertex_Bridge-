"""
Bridge Analysis Pipeline

Main orchestration module that coordinates all analysis components.
"""

import logging
from pathlib import Path
from typing import Optional
from datetime import datetime

from .parsers import CADParser, LayerAnalyzer, GeometryExtractor
from .reasoning.wall_classifier import WallClassifier
from .reasoning.opening_detector import OpeningDetector
from .reasoning.structural_analyzer import StructuralAnalyzer
from .construction.validation_engine import ValidationEngine
from .construction.conflict_detector import ConflictDetector
from .vertex.knowledge_processor import get_knowledge_base
from .vertex.checklist_generator import ChecklistGenerator, Checklist
from .vertex.guidance_generator import GuidanceGenerator
from .vertex.schedule_generator import ScheduleGenerator, Schedule
from .models.cad_models import ProjectAnalysis, ProjectSummary
from .models.analysis_result import UnifiedAnalysisResult, ConfidenceLevel, DataSource
from .config import get_config

logger = logging.getLogger(__name__)


class BridgeAnalysisPipeline:
    """
    Main analysis pipeline orchestrating the 9-step workflow.
    
    Steps:
    1. File Ingestion - Parse CAD files
    2. Deep Analysis - Extract geometry and classify layers
    3. Construction Intelligence - Classify walls, detect openings
    4. Vertex BD Knowledge - Load procedural intelligence
    5. Vertex Startup Guide - Initialize project settings
    6. Auto-Generated Checklist - Create task list
    7. Data Access - Generate schedules
    8. Step-by-Step Guidance - Provide instructions
    9. Error Detection - Validate and detect conflicts
    
    Usage:
        pipeline = BridgeAnalysisPipeline()
        result = pipeline.analyze("path/to/file.dxf")
        
        # Access results
        print(result.summary)
        for warning in result.warnings:
            print(warning.message)
    """
    
    def __init__(self, project_id: Optional[str] = None):
        self.config = get_config()
        self.project_id = project_id or self._generate_project_id()
        
        # Pipeline state
        self._project: Optional[ProjectAnalysis] = None
        self._unified_result: Optional[UnifiedAnalysisResult] = None
        self._checklist: Optional[Checklist] = None
        self._schedules: Optional[dict[str, Schedule]] = None
    
    def analyze(self, file_path: str, project_name: str = "") -> ProjectAnalysis:
        """
        Run the full analysis pipeline.
        
        Args:
            file_path: Path to CAD file (.dwg or .dxf)
            project_name: Optional project name
            
        Returns:
            ProjectAnalysis with all results
        """
        logger.info(f"Starting analysis pipeline for {file_path}")
        
        # Initialize project analysis
        self._project = ProjectAnalysis(
            project_id=self.project_id,
            project_name=project_name or Path(file_path).stem,
            source_files=[file_path],
        )
        
        try:
            # Step 1: File Ingestion
            logger.info("Step 1: File Ingestion")
            cad_doc = self._ingest_file(file_path)
            
            # Step 2: Deep Analysis
            logger.info("Step 2: Deep Analysis")
            layer_analysis = self._analyze_layers(cad_doc)
            
            # Step 3: Construction Intelligence
            logger.info("Step 3: Construction Intelligence")
            self._extract_and_classify_geometry(cad_doc, layer_analysis)
            
            # Step 4: Vertex BD Knowledge
            logger.info("Step 4: Loading Vertex BD Knowledge")
            self._load_vertex_knowledge()
            
            # Step 5-8: Generate outputs
            logger.info("Step 5-8: Generating outputs")
            self._generate_outputs()
            
            # Step 9: Error Detection
            logger.info("Step 9: Error Detection")
            self._validate_project()
            
            # Update summary
            self._update_summary()
            
            logger.info(f"Analysis complete: {len(self._project.walls)} walls, "
                       f"{len(self._project.openings)} openings, "
                       f"{len(self._project.warnings)} warnings")
            
        except Exception as e:
            logger.error(f"Pipeline error: {e}")
            raise
        
        return self._project
    
    @property
    def project(self) -> Optional[ProjectAnalysis]:
        """Get current project analysis."""
        return self._project
    
    @property
    def unified_result(self) -> Optional[UnifiedAnalysisResult]:
        """
        Get the canonical UnifiedAnalysisResult.
        
        This is the PRIMARY OUTPUT for downstream modules:
        - ExecutionPlanner
        - ProceduralAuthority
        - ComplianceAuthority
        
        CAD analysis = VERIFIED confidence
        """
        if not self._project:
            return None
        
        # Create unified result if not already cached
        if not self._unified_result:
            self._unified_result = UnifiedAnalysisResult.from_cad_analysis(
                project_id=self._project.project_id,
                project_name=self._project.project_name,
                walls=self._project.walls,
                openings=self._project.openings,
                structural=self._project.structural_elements,
                trusses=self._project.trusses,
                floors=self._project.floors,
                warnings=self._project.warnings,
                cad_file=self._project.source_files[0] if self._project.source_files else None,
            )
        
        return self._unified_result
    
    @property
    def checklist(self) -> Optional[Checklist]:
        """Get generated checklist."""
        return self._checklist
    
    @property
    def schedules(self) -> Optional[dict[str, Schedule]]:
        """Get generated schedules."""
        return self._schedules
    
    def get_guidance(self, step_number: int):
        """Get guidance for a specific step."""
        if not self._project:
            return None
        generator = GuidanceGenerator(self._project)
        return generator.get_step_guidance(step_number)
    
    def _ingest_file(self, file_path: str):
        """Step 1: Ingest CAD file."""
        parser = CADParser()
        return parser.parse(file_path)
    
    def _analyze_layers(self, cad_doc):
        """Step 2: Analyze layers."""
        analyzer = LayerAnalyzer(cad_doc)
        return analyzer.classify_all()
    
    def _extract_and_classify_geometry(self, cad_doc, layer_analysis):
        """Step 3: Extract and classify geometry."""
        # Extract geometry (GeometryExtractor creates its own LayerAnalyzer internally)
        extractor = GeometryExtractor(cad_doc)
        walls = extractor.extract_walls()
        openings = extractor.extract_openings()
        
        # Classify walls
        wall_classifier = WallClassifier(walls)
        wall_classifier.classify_all()
        
        # Detect opening details
        opening_detector = OpeningDetector(openings, walls)
        opening_detector.detect_all()
        
        # Analyze structure
        structural_analyzer = StructuralAnalyzer(walls)
        structural_result = structural_analyzer.analyze()
        
        # Update project
        self._project.walls = walls
        self._project.openings = openings
        
        # Add structural warnings
        for warning in structural_result.warnings:
            from .models.cad_models import ValidationWarning, WarningSeverity
            self._project.warnings.append(ValidationWarning(
                id=f"structural_{len(self._project.warnings)}",
                severity=WarningSeverity.WARNING,
                category="structural",
                message=warning,
            ))
    
    def _load_vertex_knowledge(self):
        """Step 4: Load Vertex BD knowledge."""
        kb = get_knowledge_base()
        # Knowledge base is loaded as singleton
        logger.info(f"Loaded {len(kb.get_all_steps())} Vertex BD steps")
    
    def _generate_outputs(self):
        """Steps 5-8: Generate checklists, schedules, guidance."""
        # Generate checklist (Step 6)
        checklist_gen = ChecklistGenerator(self._project)
        self._checklist = checklist_gen.generate()
        
        # Generate schedules (Step 7)
        schedule_gen = ScheduleGenerator(self._project)
        self._schedules = schedule_gen.generate_all_schedules()
    
    def _validate_project(self):
        """Step 9: Validate and detect conflicts."""
        # Run validation engine
        validator = ValidationEngine(self._project)
        validation_result = validator.validate_all()
        
        # Run conflict detector
        conflict_detector = ConflictDetector(self._project)
        conflicts = conflict_detector.detect_all()
        
        logger.info(f"Validation complete: {len(validation_result.errors)} errors, "
                   f"{len(validation_result.warnings)} warnings, "
                   f"{len(conflicts)} conflicts")
    
    def _update_summary(self):
        """Update project summary with final counts."""
        summary = self._project.summary
        
        # Count wall types
        from .models.cad_models import WallType
        summary.external_walls = len([
            w for w in self._project.walls 
            if w.wall_type == WallType.EXTERNAL
        ])
        summary.internal_lb_walls = len([
            w for w in self._project.walls 
            if w.wall_type == WallType.INTERNAL_LOAD_BEARING
        ])
        summary.internal_nlb_walls = len([
            w for w in self._project.walls 
            if w.wall_type == WallType.INTERNAL_NON_LOAD_BEARING
        ])
        
        # Count opening types
        summary.doors = len([
            o for o in self._project.openings if o.is_door
        ])
        summary.windows = len([
            o for o in self._project.openings if o.is_window
        ])
        summary.cavity_sliders = len([
            o for o in self._project.openings if o.is_cavity_slider
        ])
        
        # Other counts
        summary.total_trusses = len(self._project.trusses)
        summary.total_roof_panels = len(self._project.roof_panels)
        summary.total_structural_elements = len(self._project.structural_elements)
    
    def _generate_project_id(self) -> str:
        """Generate a unique project ID."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"project_{timestamp}"


def run_analysis(file_path: str, project_id: Optional[str] = None) -> ProjectAnalysis:
    """
    Convenience function to run analysis pipeline.
    
    Args:
        file_path: Path to CAD file
        project_id: Optional project ID
        
    Returns:
        ProjectAnalysis result
    """
    pipeline = BridgeAnalysisPipeline(project_id)
    return pipeline.analyze(file_path)
