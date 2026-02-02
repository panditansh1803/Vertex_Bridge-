"""
Tests for construction logic modules.
"""

import pytest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.models.cad_models import (
    Wall, WallType, Opening, OpeningType, Point2D,
    ProjectAnalysis, ProjectSummary, ValidationWarning, WarningSeverity
)
from src.construction.validation_engine import ValidationEngine, ValidationResult
from src.construction.conflict_detector import ConflictDetector, Conflict
from src.construction.panelization_engine import PanelizationEngine
from src.config import get_config


class TestValidationEngine:
    """Test validation engine."""
    
    @pytest.fixture
    def sample_project(self):
        """Create sample project for testing."""
        walls = [
            Wall(id="W1", start_point=Point2D(0, 0), end_point=Point2D(10000, 0),
                 thickness=90, height=2700, wall_type=WallType.EXTERNAL, bmt=0.75, layer="A-WALL"),
            Wall(id="W2", start_point=Point2D(0, 4000), end_point=Point2D(5000, 4000),
                 thickness=70, height=2655, wall_type=WallType.INTERNAL_NON_LOAD_BEARING, 
                 bmt=0.55, layer="A-WALL-INT"),
        ]
        openings = [
            Opening(id="D1", opening_type=OpeningType.DOOR_INTERNAL, width=873, height=2160,
                    sill_height=0, header_height=2130, parent_wall_id="W2"),
        ]
        return ProjectAnalysis(
            project_id="TEST_001",
            project_name="Test Project",
            walls=walls,
            openings=openings,
        )
    
    def test_validation_runs(self, sample_project):
        validator = ValidationEngine(sample_project)
        result = validator.validate_all()
        
        assert isinstance(result, ValidationResult)
    
    def test_bmt_validation(self, sample_project):
        # Set invalid BMT
        sample_project.walls[0].bmt = 0.5  # External wall with low BMT
        
        validator = ValidationEngine(sample_project)
        result = validator.validate_all()
        
        # Should have error for low BMT
        bmt_errors = [w for w in result.errors if w.category == "bmt"]
        assert len(bmt_errors) >= 1
    
    def test_valid_project_passes(self, sample_project):
        validator = ValidationEngine(sample_project)
        result = validator.validate_all()
        
        # With proper BMT values, should be valid
        assert result.is_valid


class TestConflictDetector:
    """Test conflict detection."""
    
    @pytest.fixture
    def project_with_conflicts(self):
        """Create project with intentional conflicts."""
        walls = [
            Wall(id="W1", start_point=Point2D(0, 0), end_point=Point2D(5000, 0),
                 thickness=90, height=2700, wall_type=WallType.EXTERNAL, bmt=0.75, layer="A-WALL"),
        ]
        # Opening with no valid parent wall
        openings = [
            Opening(id="D1", opening_type=OpeningType.DOOR_INTERNAL, width=873, height=2160,
                    sill_height=0, header_height=2130, parent_wall_id="W_NOTEXIST"),
        ]
        return ProjectAnalysis(
            project_id="TEST_002",
            project_name="Conflict Test",
            walls=walls,
            openings=openings,
        )
    
    def test_orphan_opening_detection(self, project_with_conflicts):
        detector = ConflictDetector(project_with_conflicts)
        conflicts = detector.detect_all()
        
        orphan_conflicts = [c for c in conflicts if c.conflict_type == "orphan_opening"]
        assert len(orphan_conflicts) >= 1


class TestPanelizationEngine:
    """Test panelization logic."""
    
    def test_panel_breaks(self):
        engine = PanelizationEngine()
        
        # Long panel needs breaks
        breaks = engine.calculate_panel_breaks(5000, max_panel_size=2400)
        assert len(breaks) >= 1
    
    def test_short_panel_no_breaks(self):
        engine = PanelizationEngine()
        
        # Short panel doesn't need breaks
        breaks = engine.calculate_panel_breaks(2000, max_panel_size=2400)
        assert len(breaks) == 0
    
    def test_panel_dimension_validation(self):
        engine = PanelizationEngine()
        
        # Valid dimensions
        is_valid, issues = engine.validate_panel_dimensions(2000, 5000)
        assert is_valid
        assert len(issues) == 0
    
    def test_oversized_panel_validation(self):
        engine = PanelizationEngine()
        config = get_config()
        
        # Oversized panel
        is_valid, issues = engine.validate_panel_dimensions(3000, 7000)
        assert not is_valid
        assert len(issues) >= 1
    
    def test_rafter_spacing(self):
        engine = PanelizationEngine()
        
        assert engine.get_rafter_spacing("metal") == 1200
        assert engine.get_rafter_spacing("tile") == 600


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
