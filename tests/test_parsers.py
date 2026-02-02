"""
Tests for CAD parsing modules.
"""

import pytest
from pathlib import Path
import sys

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.models.cad_models import (
    Point2D, Point3D, BoundingBox, CADLayer, CADLine, CADBlock,
    Wall, WallType, Opening, OpeningType
)
from src.parsers.layer_analyzer import LayerAnalyzer, LayerType, ClassifiedLayer
from src.parsers.geometry_extractor import GeometryExtractor, WallCandidate
from src.config import get_config


class TestPoint2D:
    """Test Point2D dataclass."""
    
    def test_creation(self):
        p = Point2D(100, 200)
        assert p.x == 100
        assert p.y == 200
    
    def test_distance_to(self):
        p1 = Point2D(0, 0)
        p2 = Point2D(3, 4)
        assert p1.distance_to(p2) == 5.0
    
    def test_distance_to_same_point(self):
        p = Point2D(100, 100)
        assert p.distance_to(p) == 0.0


class TestBoundingBox:
    """Test BoundingBox dataclass."""
    
    def test_dimensions(self):
        bbox = BoundingBox(
            min_point=Point2D(0, 0),
            max_point=Point2D(1000, 500)
        )
        assert bbox.width == 1000
        assert bbox.height == 500
    
    def test_center(self):
        bbox = BoundingBox(
            min_point=Point2D(0, 0),
            max_point=Point2D(100, 100)
        )
        center = bbox.center
        assert center.x == 50
        assert center.y == 50


class TestWall:
    """Test Wall dataclass."""
    
    def test_wall_length(self):
        wall = Wall(
            id="W1",
            start_point=Point2D(0, 0),
            end_point=Point2D(3000, 0),
            thickness=90,
            height=2700,
            wall_type=WallType.EXTERNAL,
            bmt=0.75,
            layer="A-WALL"
        )
        assert wall.length == 3000
    
    def test_wall_horizontal(self):
        wall = Wall(
            id="W1",
            start_point=Point2D(0, 0),
            end_point=Point2D(3000, 0),
            thickness=90,
            height=2700,
            wall_type=WallType.EXTERNAL,
            bmt=0.75,
            layer="A-WALL"
        )
        assert wall.is_horizontal == True
    
    def test_wall_vertical(self):
        wall = Wall(
            id="W1",
            start_point=Point2D(0, 0),
            end_point=Point2D(0, 3000),
            thickness=90,
            height=2700,
            wall_type=WallType.EXTERNAL,
            bmt=0.75,
            layer="A-WALL"
        )
        assert wall.is_horizontal == False


class TestOpening:
    """Test Opening dataclass."""
    
    def test_door_detection(self):
        opening = Opening(
            id="D1",
            opening_type=OpeningType.DOOR_INTERNAL,
            width=873,
            height=2160,
            sill_height=0,
            header_height=2130,
            parent_wall_id="W1"
        )
        assert opening.is_door == True
        assert opening.is_window == False
    
    def test_window_detection(self):
        opening = Opening(
            id="WIN1",
            opening_type=OpeningType.WINDOW,
            width=1200,
            height=1400,
            sill_height=870,
            header_height=2130,
            parent_wall_id="W1"
        )
        assert opening.is_door == False
        assert opening.is_window == True


class TestLayerAnalyzer:
    """Test LayerAnalyzer functionality."""
    
    def test_wall_layer_detection(self):
        layers = [
            CADLayer(name="A-WALL", color=7, is_visible=True),
            CADLayer(name="DIMS", color=5, is_visible=True),
        ]
        analyzer = LayerAnalyzer(layers)
        classified = analyzer.analyze()
        
        wall_layers = [c for c in classified if c.layer_type == LayerType.WALL]
        assert len(wall_layers) >= 1
        assert wall_layers[0].original_layer.name == "A-WALL"
    
    def test_dimension_layer_detection(self):
        layers = [
            CADLayer(name="DIM", color=1, is_visible=True),
            CADLayer(name="DIMENSIONS", color=2, is_visible=True),
        ]
        analyzer = LayerAnalyzer(layers)
        classified = analyzer.analyze()
        
        dim_layers = [c for c in classified if c.layer_type == LayerType.DIMENSION]
        assert len(dim_layers) >= 1
    
    def test_door_layer_detection(self):
        layers = [
            CADLayer(name="A-DOOR", color=3, is_visible=True),
            CADLayer(name="DOORS", color=4, is_visible=True),
        ]
        analyzer = LayerAnalyzer(layers)
        classified = analyzer.analyze()
        
        door_layers = [c for c in classified if c.layer_type == LayerType.DOOR]
        assert len(door_layers) >= 1


class TestConfig:
    """Test configuration loading."""
    
    def test_config_loads(self):
        config = get_config()
        assert config is not None
    
    def test_vertex_bd_settings(self):
        config = get_config()
        assert config.vertex_bd.external_wall_min_bmt == 0.75
        assert config.vertex_bd.internal_lb_min_bmt == 0.75
        assert config.vertex_bd.internal_nlb_min_bmt == 0.55
    
    def test_span_limits(self):
        config = get_config()
        assert config.vertex_bd.max_span_without_lb == 6200
        assert config.vertex_bd.max_truss_length == 12000
    
    def test_truss_spacing(self):
        config = get_config()
        assert config.vertex_bd.truss_spacing_metal == 1200
        assert config.vertex_bd.truss_spacing_tile == 600


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
