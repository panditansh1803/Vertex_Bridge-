"""
Vertex BD Knowledge Processor Module

Processes the Vertex Master Guide into executable procedural intelligence.
"""

import re
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from ..config import get_config

logger = logging.getLogger(__name__)


@dataclass
class VertexAction:
    """A single action to perform in Vertex BD."""
    action_id: str
    description: str
    vertex_path: str  # e.g., "File >> Open file"
    parameters: dict[str, str] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


@dataclass
class VertexStep:
    """A step from the Vertex BD detailing manual."""
    step_number: int
    title: str
    description: str
    actions: list[VertexAction] = field(default_factory=list)
    prerequisites: list[int] = field(default_factory=list)
    common_mistakes: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


class VertexKnowledgeBase:
    """
    Knowledge base built from the Vertex Master Guide.
    
    Provides:
    - Step-by-step procedures
    - Vertex BD UI paths
    - Parameter values
    - Common mistake warnings
    
    Usage:
        kb = VertexKnowledgeBase()
        kb.load_guide("Vertex_Master_Guide.txt")
        
        step = kb.get_step(6)  # Get wall generation step
        print(step.title)  # "Generating the walls for the Ground Floor"
    """
    
    def __init__(self):
        self.config = get_config()
        self.steps: dict[int, VertexStep] = {}
        self._loaded = False
    
    def load_guide(self, guide_path: Optional[str] = None) -> bool:
        """
        Load and parse the Vertex Master Guide.
        
        Args:
            guide_path: Path to guide file, uses default if not provided
            
        Returns:
            True if loaded successfully
        """
        if guide_path is None:
            guide_path = str(self.config.project.vertex_guide_path)
        
        path = Path(guide_path)
        if not path.exists():
            logger.error(f"Vertex guide not found: {guide_path}")
            return False
        
        try:
            content = path.read_text(encoding='utf-8', errors='ignore')
            self._parse_guide(content)
            self._loaded = True
            logger.info(f"Loaded {len(self.steps)} steps from Vertex guide")
            return True
        except Exception as e:
            logger.error(f"Failed to load Vertex guide: {e}")
            return False
    
    def get_step(self, step_number: int) -> Optional[VertexStep]:
        """Get a specific step by number."""
        self._ensure_loaded()
        return self.steps.get(step_number)
    
    def get_all_steps(self) -> list[VertexStep]:
        """Get all steps in order."""
        self._ensure_loaded()
        return [
            self.steps[n] for n in sorted(self.steps.keys())
        ]
    
    def get_steps_for_phase(self, phase: str) -> list[VertexStep]:
        """
        Get steps for a specific phase of work.
        
        Phases:
        - "setup": Steps 1-5 (project setup, DWG import)
        - "walls": Steps 6-7 (wall generation)
        - "openings": Steps 9-10 (doors and windows)
        - "roof": Steps 11-13 (ceiling, roof, trusses)
        - "structural": Step 14 (structural steel)
        - "panels": Steps 16-21 (panel generation)
        - "finalize": Steps 28-33 (drawings, CSV, final)
        """
        phase_ranges = {
            "setup": (1, 5),
            "walls": (6, 8),
            "openings": (9, 10),
            "roof": (11, 13),
            "structural": (14, 15),
            "panels": (16, 27),
            "finalize": (28, 33),
        }
        
        if phase not in phase_ranges:
            return []
        
        start, end = phase_ranges[phase]
        return [
            self.steps[n] for n in sorted(self.steps.keys())
            if start <= n <= end
        ]
    
    def _ensure_loaded(self) -> None:
        """Ensure guide is loaded."""
        if not self._loaded:
            self.load_guide()
    
    def _parse_guide(self, content: str) -> None:
        """Parse the guide content into structured steps."""
        # Split by step headers
        # Match patterns like "Step 1", "Step 6", etc.
        step_pattern = r'^Step\s+(\d+)\s*$'
        
        lines = content.split('\n')
        current_step_num = None
        current_content: list[str] = []
        
        for line in lines:
            match = re.match(step_pattern, line.strip())
            if match:
                # Save previous step
                if current_step_num is not None:
                    self._parse_step_content(current_step_num, current_content)
                
                # Start new step
                current_step_num = int(match.group(1))
                current_content = []
            else:
                current_content.append(line)
        
        # Save last step
        if current_step_num is not None:
            self._parse_step_content(current_step_num, current_content)
        
        # Add hardcoded step data for critical steps
        self._add_hardcoded_steps()
    
    def _parse_step_content(self, step_num: int, lines: list[str]) -> None:
        """Parse content for a specific step."""
        content = '\n'.join(lines)
        
        # Extract title (first non-empty line, often after step number)
        title = ""
        for line in lines:
            line = line.strip()
            if line and not line.startswith('Page') and len(line) > 5:
                # Skip page markers and short lines
                title = line
                break
        
        # Extract actions (lines starting with numbers or containing ">>")
        actions = []
        action_pattern = r'(\d+)\)\s*(.+)'
        path_pattern = r'(.+?)\s*>>\s*(.+)'
        
        for line in lines:
            line = line.strip()
            
            # Numbered action
            action_match = re.match(action_pattern, line)
            if action_match:
                action_num = action_match.group(1)
                action_text = action_match.group(2)
                
                # Check for Vertex path
                vertex_path = ""
                path_match = re.search(path_pattern, action_text)
                if path_match:
                    vertex_path = action_text
                
                actions.append(VertexAction(
                    action_id=f"step{step_num}_action{action_num}",
                    description=action_text,
                    vertex_path=vertex_path,
                ))
        
        # Extract notes
        notes = []
        note_pattern = r'NOTE:\s*(.+)'
        for line in lines:
            note_match = re.search(note_pattern, line)
            if note_match:
                notes.append(note_match.group(1).strip())
        
        self.steps[step_num] = VertexStep(
            step_number=step_num,
            title=title[:100] if title else f"Step {step_num}",
            description=content[:500],  # Truncate long descriptions
            actions=actions,
            notes=notes,
        )
    
    def _add_hardcoded_steps(self) -> None:
        """Add critical step data that should always be present."""
        # Step 3: Creating a new job
        if 3 not in self.steps or not self.steps[3].actions:
            self.steps[3] = VertexStep(
                step_number=3,
                title="Creating a new job",
                description="Set up a new project in Vertex BD",
                actions=[
                    VertexAction(
                        action_id="step3_1",
                        description="Insert Job Number in Project ID box",
                        vertex_path="Project Properties",
                    ),
                    VertexAction(
                        action_id="step3_2",
                        description="Insert Job Address in Name box",
                        vertex_path="Project Properties",
                    ),
                    VertexAction(
                        action_id="step3_3",
                        description="Choose appropriate template",
                        vertex_path="File >> New >> Templates",
                    ),
                ],
            )
        
        # Step 4: Set Project Parameters
        if 4 not in self.steps:
            self.steps[4] = VertexStep(
                step_number=4,
                title="Set Project Parameters",
                description="Configure project settings including floor heights and joinery",
                actions=[
                    VertexAction(
                        action_id="step4_1",
                        description="Go to Settings >> Design Settings >> Project Parameters",
                        vertex_path="Settings >> Design Settings >> Project Parameters",
                    ),
                    VertexAction(
                        action_id="step4_2",
                        description="Insert ground floor height and joinery height",
                        vertex_path="Project Parameters dialog",
                        parameters={"ground_floor": "2700", "joinery_height": "2100"},
                    ),
                ],
            )
        
        # Step 5: Import DWG
        if 5 not in self.steps:
            self.steps[5] = VertexStep(
                step_number=5,
                title="Import DWG into Vertex",
                description="Import architectural CAD file as reference",
                actions=[
                    VertexAction(
                        action_id="step5_1",
                        description="Go to File >> Open file and select DWG",
                        vertex_path="File >> Open file",
                    ),
                    VertexAction(
                        action_id="step5_2",
                        description="Save as .vxp file in job folder",
                        vertex_path="File >> Save as",
                    ),
                    VertexAction(
                        action_id="step5_3",
                        description="Open Reference Drawing and load the .vxp",
                        vertex_path="Reference Drawing >> Open Reference Drawing or Model",
                    ),
                    VertexAction(
                        action_id="step5_4",
                        description="Move bottom left corner to reference point",
                        vertex_path="Reference Drawings >> Move",
                        notes=["Press Shift+A after moving"],
                    ),
                    VertexAction(
                        action_id="step5_5",
                        description="Select relevant layers",
                        vertex_path="Reference Drawings >> Select Layer",
                    ),
                ],
            )
        
        # Step 6: Generating walls
        if 6 not in self.steps:
            self.steps[6] = VertexStep(
                step_number=6,
                title="Generating the walls for the Ground Floor",
                description="Create external and internal walls",
                actions=[
                    VertexAction(
                        action_id="step6_1",
                        description="Pick external walls (clockwise, arrow pointing out)",
                        vertex_path="Wall >> External Wall type",
                        notes=["Press 'I' to lock vertical, 'U' for horizontal"],
                    ),
                    VertexAction(
                        action_id="step6_2",
                        description="Pick internal non-load-bearing walls",
                        vertex_path="Wall >> Internal NLB Wall type",
                        notes=["Arrow shows side with more space for label"],
                    ),
                    VertexAction(
                        action_id="step6_3",
                        description="Check wall connections (red = connected, blue = not)",
                        vertex_path="Select wall >> View edge circles",
                    ),
                    VertexAction(
                        action_id="step6_4",
                        description="Create T or corner connections as needed",
                        vertex_path="Right click edge >> Create T connection or Corner",
                    ),
                ],
                common_mistakes=[
                    "90mm wall gap: SF 89mm profile creates 1mm gap - external gap inside, internal center profile",
                    "Forgetting to check wall connections before generating parts",
                ],
            )


# Singleton instance
_knowledge_base: Optional[VertexKnowledgeBase] = None


def get_knowledge_base() -> VertexKnowledgeBase:
    """Get the global knowledge base instance."""
    global _knowledge_base
    if _knowledge_base is None:
        _knowledge_base = VertexKnowledgeBase()
        _knowledge_base.load_guide()
    return _knowledge_base
