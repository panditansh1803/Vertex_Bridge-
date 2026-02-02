"""
Layer Analyzer Module

Intelligently classifies CAD layers by their content and naming patterns.
"""

import re
from enum import Enum
from dataclasses import dataclass
from typing import Optional

from .dwg_parser import CADDocument, CADLayer
from ..config import get_config


class LayerType(Enum):
    """Layer classification types."""
    WALL = "wall"
    DOOR = "door"
    WINDOW = "window"
    DIMENSION = "dimension"
    GRID = "grid"
    STRUCTURAL = "structural"
    FURNITURE = "furniture"
    ANNOTATION = "annotation"
    HATCH = "hatch"
    REFERENCE = "reference"
    UNKNOWN = "unknown"


@dataclass
class ClassifiedLayer:
    """Layer with classification metadata."""
    layer: CADLayer
    layer_type: LayerType
    confidence: float  # 0.0 - 1.0
    is_relevant: bool  # Should be processed for framing


class LayerAnalyzer:
    """
    Analyzes and classifies CAD layers.
    
    Uses pattern matching on layer names and entity analysis
    to determine what each layer contains.
    
    Usage:
        analyzer = LayerAnalyzer(cad_document)
        classified = analyzer.classify_all()
        
        wall_layers = analyzer.get_layers_by_type(LayerType.WALL)
    """
    
    def __init__(self, document: Optional[CADDocument] = None):
        self.config = get_config()
        self.document = document
        self._classified: dict[str, ClassifiedLayer] = {}
    
    def classify_all(self) -> list[ClassifiedLayer]:
        """
        Classify all layers in the document.
        
        Returns:
            List of ClassifiedLayer objects
        """
        if not self.document:
            return []
        
        self._classified.clear()
        
        for layer in self.document.layers:
            classified = self._classify_layer(layer)
            self._classified[layer.name] = classified
        
        return list(self._classified.values())
    
    def classify_layer(self, layer_name: str) -> ClassifiedLayer:
        """Classify a single layer by name."""
        if layer_name in self._classified:
            return self._classified[layer_name]
        
        # Create a dummy layer for classification
        layer = CADLayer(name=layer_name, color=7)
        return self._classify_layer(layer)
    
    def get_layers_by_type(self, layer_type: LayerType) -> list[ClassifiedLayer]:
        """Get all layers of a specific type."""
        return [cl for cl in self._classified.values() if cl.layer_type == layer_type]
    
    def get_relevant_layers(self) -> list[ClassifiedLayer]:
        """Get all layers relevant to steel framing."""
        return [cl for cl in self._classified.values() if cl.is_relevant]
    
    def _classify_layer(self, layer: CADLayer) -> ClassifiedLayer:
        """Classify a layer based on its name and properties."""
        name = layer.name.upper()
        
        # Check patterns in order of specificity
        checks = [
            (LayerType.WALL, self.config.cad_parser.wall_layer_patterns),
            (LayerType.DOOR, self.config.cad_parser.door_layer_patterns),
            (LayerType.WINDOW, self.config.cad_parser.window_layer_patterns),
            (LayerType.DIMENSION, self.config.cad_parser.dimension_layer_patterns),
            (LayerType.GRID, self.config.cad_parser.grid_layer_patterns),
        ]
        
        for layer_type, patterns in checks:
            confidence = self._match_patterns(name, patterns)
            if confidence > 0.5:
                return ClassifiedLayer(
                    layer=layer,
                    layer_type=layer_type,
                    confidence=confidence,
                    is_relevant=layer_type in [
                        LayerType.WALL, LayerType.DOOR, 
                        LayerType.WINDOW, LayerType.DIMENSION
                    ],
                )
        
        # Additional pattern matching for other types
        structural_confidence = self._match_structural(name)
        if structural_confidence > 0.5:
            return ClassifiedLayer(
                layer=layer,
                layer_type=LayerType.STRUCTURAL,
                confidence=structural_confidence,
                is_relevant=True,
            )
        
        # Default to unknown
        return ClassifiedLayer(
            layer=layer,
            layer_type=LayerType.UNKNOWN,
            confidence=0.0,
            is_relevant=False,
        )
    
    def _match_patterns(self, name: str, patterns: list[str]) -> float:
        """
        Match layer name against patterns.
        
        Returns confidence score 0.0 - 1.0
        """
        for pattern in patterns:
            pattern_upper = pattern.upper()
            
            # Exact match
            if name == pattern_upper:
                return 1.0
            
            # Contains match
            if pattern_upper in name:
                return 0.8
            
            # Prefix/suffix match
            if name.startswith(pattern_upper) or name.endswith(pattern_upper):
                return 0.7
            
            # Word boundary match (e.g., "A-WALL-EXT" matches "WALL")
            if re.search(rf'\b{re.escape(pattern_upper)}\b', name):
                return 0.75
        
        return 0.0
    
    def _match_structural(self, name: str) -> float:
        """Match structural layer patterns."""
        patterns = [
            "STRUCT", "STEEL", "COLUMN", "BEAM", "FRAME",
            "POST", "BRACE", "S-", "STR-", "FOUNDATION"
        ]
        
        for pattern in patterns:
            if pattern in name:
                return 0.8
        
        return 0.0


def analyze_layers(document: CADDocument) -> dict[str, list[str]]:
    """
    Quick utility to analyze layers and group by type.
    
    Args:
        document: Parsed CAD document
        
    Returns:
        Dict mapping layer type names to lists of layer names
    """
    analyzer = LayerAnalyzer(document)
    classified = analyzer.classify_all()
    
    result: dict[str, list[str]] = {}
    
    for cl in classified:
        type_name = cl.layer_type.value
        if type_name not in result:
            result[type_name] = []
        result[type_name].append(cl.layer.name)
    
    return result
