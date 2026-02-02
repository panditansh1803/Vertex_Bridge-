"""
Tests for Vertex BD intelligence modules.
"""

import pytest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.models.cad_models import (
    Wall, WallType, Opening, OpeningType, Point2D,
    ProjectAnalysis, ProjectSummary
)
from src.vertex.knowledge_processor import VertexKnowledgeBase, VertexStep, get_knowledge_base
from src.vertex.checklist_generator import ChecklistGenerator, Checklist, ChecklistStatus
from src.vertex.guidance_generator import GuidanceGenerator, GuidanceStep
from src.vertex.schedule_generator import ScheduleGenerator, Schedule


class TestVertexKnowledgeBase:
    """Test Vertex knowledge base."""
    
    def test_knowledge_base_creation(self):
        kb = VertexKnowledgeBase()
        assert kb is not None
    
    def test_get_step(self):
        kb = get_knowledge_base()
        step = kb.get_step(6)  # Wall generation step
        
        if step:
            assert step.step_number == 6
            assert "wall" in step.title.lower() or len(step.title) > 0
    
    def test_get_all_steps(self):
        kb = get_knowledge_base()
        steps = kb.get_all_steps()
        
        # Should have some steps
        assert len(steps) >= 1
    
    def test_get_steps_for_phase(self):
        kb = get_knowledge_base()
        
        wall_steps = kb.get_steps_for_phase("walls")
        # Steps 6-8 are wall-related
        assert all(6 <= s.step_number <= 8 for s in wall_steps)


class TestChecklistGenerator:
    """Test checklist generation."""
    
    @pytest.fixture
    def sample_project(self):
        """Create sample project."""
        walls = [
            Wall(id="W1", start_point=Point2D(0, 0), end_point=Point2D(10000, 0),
                 thickness=90, height=2700, wall_type=WallType.EXTERNAL, bmt=0.75, layer="A-WALL"),
            Wall(id="W2", start_point=Point2D(5000, 0), end_point=Point2D(5000, 4000),
                 thickness=70, height=2655, wall_type=WallType.INTERNAL_NON_LOAD_BEARING, 
                 bmt=0.55, layer="A-WALL-INT"),
        ]
        openings = [
            Opening(id="D1", opening_type=OpeningType.DOOR_INTERNAL, width=873, height=2160,
                    sill_height=0, header_height=2130, parent_wall_id="W2"),
            Opening(id="WIN1", opening_type=OpeningType.WINDOW, width=1200, height=1400,
                    sill_height=870, header_height=2130, parent_wall_id="W1"),
        ]
        project = ProjectAnalysis(
            project_id="TEST_001",
            project_name="Test Project",
            walls=walls,
            openings=openings,
        )
        project.summary = ProjectSummary(
            external_walls=1,
            internal_lb_walls=0,
            internal_nlb_walls=1,
            doors=1,
            windows=1,
        )
        return project
    
    def test_checklist_generation(self, sample_project):
        generator = ChecklistGenerator(sample_project)
        checklist = generator.generate()
        
        assert isinstance(checklist, Checklist)
        assert len(checklist.items) > 0
    
    def test_checklist_has_setup_items(self, sample_project):
        generator = ChecklistGenerator(sample_project)
        checklist = generator.generate()
        
        setup_items = [i for i in checklist.items if "setup" in i.id or i.step_number <= 5]
        assert len(setup_items) >= 1
    
    def test_checklist_has_wall_items(self, sample_project):
        generator = ChecklistGenerator(sample_project)
        checklist = generator.generate()
        
        wall_items = [i for i in checklist.items if "wall" in i.id.lower()]
        assert len(wall_items) >= 1
    
    def test_checklist_status_tracking(self, sample_project):
        generator = ChecklistGenerator(sample_project)
        checklist = generator.generate()
        
        # Initially all pending
        assert len(checklist.get_pending()) == len(checklist.items)
        assert checklist.progress_percent == 0.0
        
        # Mark one complete
        if checklist.items:
            checklist.items[0].status = ChecklistStatus.COMPLETED
            assert len(checklist.get_completed()) == 1


class TestGuidanceGenerator:
    """Test guidance generation."""
    
    @pytest.fixture
    def sample_project(self):
        project = ProjectAnalysis(
            project_id="TEST_001",
            project_name="Test Project",
        )
        project.summary = ProjectSummary(
            external_walls=4,
            internal_lb_walls=1,
            internal_nlb_walls=2,
            doors=3,
            windows=5,
        )
        return project
    
    def test_guidance_for_step(self, sample_project):
        generator = GuidanceGenerator(sample_project)
        guidance = generator.get_step_guidance(6)  # Wall generation
        
        if guidance:
            assert isinstance(guidance, GuidanceStep)
            assert guidance.step_number == 6
            assert guidance.reason  # Should have a reason
    
    def test_guidance_has_vertex_path(self, sample_project):
        generator = GuidanceGenerator(sample_project)
        guidance = generator.get_step_guidance(6)
        
        if guidance:
            # Should have navigation info
            assert guidance.vertex_module or guidance.vertex_path


class TestScheduleGenerator:
    """Test schedule generation."""
    
    @pytest.fixture
    def sample_project(self):
        walls = [
            Wall(id="W1", start_point=Point2D(0, 0), end_point=Point2D(10000, 0),
                 thickness=90, height=2700, wall_type=WallType.EXTERNAL, bmt=0.75, layer="A-WALL"),
            Wall(id="W2", start_point=Point2D(0, 0), end_point=Point2D(0, 8000),
                 thickness=90, height=2700, wall_type=WallType.EXTERNAL, bmt=0.75, layer="A-WALL"),
        ]
        openings = [
            Opening(id="D1", opening_type=OpeningType.DOOR_EXTERNAL, width=923, height=2160,
                    sill_height=0, header_height=2130, parent_wall_id="W1"),
            Opening(id="WIN1", opening_type=OpeningType.WINDOW, width=1200, height=1400,
                    sill_height=870, header_height=2130, parent_wall_id="W2"),
        ]
        return ProjectAnalysis(
            project_id="TEST_001",
            project_name="Test Project",
            walls=walls,
            openings=openings,
        )
    
    def test_all_schedules_generated(self, sample_project):
        generator = ScheduleGenerator(sample_project)
        schedules = generator.generate_all_schedules()
        
        assert "walls" in schedules
        assert "doors" in schedules
        assert "windows" in schedules
    
    def test_wall_schedule(self, sample_project):
        generator = ScheduleGenerator(sample_project)
        schedule = generator.generate_wall_schedule()
        
        assert isinstance(schedule, Schedule)
        assert len(schedule.entries) == 2  # Two walls
    
    def test_door_schedule(self, sample_project):
        generator = ScheduleGenerator(sample_project)
        schedule = generator.generate_door_schedule()
        
        assert len(schedule.entries) == 1  # One door
    
    def test_window_schedule(self, sample_project):
        generator = ScheduleGenerator(sample_project)
        schedule = generator.generate_window_schedule()
        
        assert len(schedule.entries) == 1  # One window
    
    def test_schedule_to_table(self, sample_project):
        generator = ScheduleGenerator(sample_project)
        schedule = generator.generate_wall_schedule()
        
        table = schedule.to_table()
        assert isinstance(table, list)
        assert len(table) == 2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
