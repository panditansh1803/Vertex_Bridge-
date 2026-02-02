"""
Tests for reasoning engine modules.
"""

import pytest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.models.cad_models import (
    Wall, WallType, Opening, OpeningType, Point2D, BoundingBox
)
from src.reasoning.wall_classifier import WallClassifier, WallClassification
from src.reasoning.opening_detector import (
    OpeningDetector, STANDARD_DOOR_OPENINGS, 
    get_standard_door_opening, get_cavity_slider_opening
)
from src.reasoning.structural_analyzer import StructuralAnalyzer


class TestWallClassifier:
    """Test wall classification logic."""
    
    @pytest.fixture
    def sample_walls(self):
        """Create sample walls for testing."""
        return [
            # External wall (on envelope edge)
            Wall(id="W1", start_point=Point2D(0, 0), end_point=Point2D(10000, 0),
                 thickness=90, height=2700, wall_type=WallType.UNKNOWN, bmt=0, layer="A-WALL"),
            Wall(id="W2", start_point=Point2D(10000, 0), end_point=Point2D(10000, 8000),
                 thickness=90, height=2700, wall_type=WallType.UNKNOWN, bmt=0, layer="A-WALL"),
            # Internal wall
            Wall(id="W5", start_point=Point2D(0, 4000), end_point=Point2D(5000, 4000),
                 thickness=70, height=2655, wall_type=WallType.UNKNOWN, bmt=0, layer="A-WALL-INT"),
        ]
    
    def test_classify_all(self, sample_walls):
        classifier = WallClassifier(sample_walls)
        classifications = classifier.classify_all()
        
        assert len(classifications) == 3
    
    def test_external_wall_bmt(self, sample_walls):
        classifier = WallClassifier(sample_walls)
        classifier.classify_all()
        
        external_walls = classifier.get_walls_by_type(WallType.EXTERNAL)
        for wall in external_walls:
            assert wall.bmt >= 0.75
    
    def test_envelope_detection(self, sample_walls):
        classifier = WallClassifier(sample_walls)
        
        # Wall on envelope edge should be detected
        wall_on_edge = sample_walls[0]  # Bottom edge wall
        classification = classifier.classify_wall(wall_on_edge)
        
        assert classification.wall_type == WallType.EXTERNAL


class TestOpeningDetector:
    """Test opening detection logic."""
    
    def test_standard_door_openings(self):
        # Test known standard door sizes
        frame = get_standard_door_opening((820, 2040))
        assert frame == (873, 2100)  # 820+53, 2040+60
    
    def test_cavity_slider_single(self):
        width = get_cavity_slider_opening(820, is_double=False)
        assert width == 1700  # 820*2 + 60
    
    def test_cavity_slider_double(self):
        width = get_cavity_slider_opening(820, is_double=True)
        assert width == 3360  # 820*4 + 80
    
    def test_door_clearance_calculation(self):
        # Verify clearance constants
        assert 673 - 620 == 53  # Door width clearance
        assert 2100 - 2040 == 60  # Door height clearance


class TestStructuralAnalyzer:
    """Test structural analysis logic."""
    
    @pytest.fixture
    def sample_walls_with_types(self):
        """Create walls with types assigned."""
        return [
            Wall(id="W1", start_point=Point2D(0, 0), end_point=Point2D(10000, 0),
                 thickness=90, height=2700, wall_type=WallType.EXTERNAL, bmt=0.75, layer="A-WALL"),
            Wall(id="W2", start_point=Point2D(10000, 0), end_point=Point2D(10000, 8000),
                 thickness=90, height=2700, wall_type=WallType.EXTERNAL, bmt=0.75, layer="A-WALL"),
            Wall(id="W3", start_point=Point2D(10000, 8000), end_point=Point2D(0, 8000),
                 thickness=90, height=2700, wall_type=WallType.EXTERNAL, bmt=0.75, layer="A-WALL"),
            Wall(id="W4", start_point=Point2D(0, 8000), end_point=Point2D(0, 0),
                 thickness=90, height=2700, wall_type=WallType.EXTERNAL, bmt=0.75, layer="A-WALL"),
        ]
    
    def test_load_bearing_wall_detection(self, sample_walls_with_types):
        analyzer = StructuralAnalyzer(sample_walls_with_types)
        lb_walls = analyzer.get_load_bearing_walls()
        
        # All external walls should be load-bearing
        assert len(lb_walls) == 4
    
    def test_span_analysis(self, sample_walls_with_types):
        analyzer = StructuralAnalyzer(sample_walls_with_types)
        result = analyzer.analyze()
        
        # Should have span analysis
        assert result.spans is not None
    
    def test_truss_analysis(self, sample_walls_with_types):
        envelope = BoundingBox(
            min_point=Point2D(0, 0),
            max_point=Point2D(10000, 8000)
        )
        analyzer = StructuralAnalyzer(sample_walls_with_types, envelope)
        result = analyzer.analyze()
        
        # Should have truss analysis
        assert result.truss_analysis is not None
        assert result.truss_analysis.spacing in [600, 1200]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
