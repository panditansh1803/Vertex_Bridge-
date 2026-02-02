"""
Bridge: CAD Analysis & Vertex BD Intelligence System

Streamlit Dashboard for analyzing CAD files and providing
Vertex BD step-by-step guidance.
"""

import streamlit as st
import logging
from pathlib import Path
import tempfile

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Page configuration
st.set_page_config(
    page_title="Bridge | CAD Analysis & Vertex BD Intelligence",
    page_icon="🌉",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom CSS - Engineering-Grade Design System (Corrected)
st.markdown("""
<style>
    /* ============================================
       FONT IMPORT - Inter Only
       ============================================ */
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400&display=swap');
    
    /* ============================================
       CSS VARIABLES
       ============================================ */
    :root {
        /* Backgrounds - OPAQUE for wave isolation */
        --bg-app: #0C0C0C;
        --bg-shell: #101010;
        --bg-panel: #141414;
        --bg-surface: #1A1A1A;
        --bg-elevated: #1E1E1E;
        
        /* Borders */
        --border-subtle: #222222;
        --border-default: #2A2A2A;
        --border-strong: #3A3A3A;
        
        /* Text */
        --text-primary: #E0E0E0;
        --text-secondary: #8A8A8A;
        --text-muted: #5A5A5A;
        
        /* Status - ONLY colors with meaning */
        --status-approved: #22C55E;
        --status-advisory: #EAB308;
        --status-blocked: #EF4444;
        --status-info: #6B7280;
    }
    
    /* ============================================
       GLOBAL RESET & FONT
       ============================================ */
    html, body, .stApp, [data-testid="stAppViewContainer"] {
        font-family: 'Inter', -apple-system, sans-serif !important;
        font-size: 13px;
        line-height: 1.45;
        color: var(--text-primary);
        background: var(--bg-app) !important;
        -webkit-font-smoothing: antialiased;
    }
    
    /* ============================================
       OPAQUE APP SHELL (isolates wave bg)
       ============================================ */
    [data-testid="stAppViewContainer"] > section {
        background: var(--bg-shell) !important;
    }
    
    .main .block-container {
        background: var(--bg-panel);
        border: 1px solid var(--border-subtle);
        border-radius: 4px;
        padding: 24px 28px !important;
        max-width: 1200px;
    }
    
    /* ============================================
       SIDEBAR - Calm, Minimal
       ============================================ */
    [data-testid="stSidebar"] {
        background: var(--bg-shell) !important;
        border-right: 1px solid var(--border-subtle);
    }
    
    [data-testid="stSidebar"] > div:first-child {
        background: var(--bg-shell) !important;
        padding-top: 20px;
    }
    
    [data-testid="stSidebar"] .stMarkdown h3 {
        font-size: 11px !important;
        font-weight: 500 !important;
        color: var(--text-muted) !important;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        margin-bottom: 12px;
    }
    
    [data-testid="stSidebar"] .stButton > button {
        font-size: 12px !important;
        font-weight: 400 !important;
        text-align: left !important;
        padding: 8px 12px !important;
        background: transparent !important;
        border: none !important;
        color: var(--text-secondary) !important;
        border-radius: 2px;
    }
    
    [data-testid="stSidebar"] .stButton > button:hover {
        background: var(--bg-surface) !important;
        color: var(--text-primary) !important;
    }
    
    /* ============================================
       TYPOGRAPHY - Strict Scale
       ============================================ */
    /* App Title - 20px/600 */
    .main-header {
        font-size: 20px;
        font-weight: 600;
        color: var(--text-primary);
        margin: 0 0 4px 0;
        line-height: 1.3;
    }
    
    /* Description - 13px/400 */
    .sub-header {
        font-size: 13px;
        font-weight: 400;
        color: var(--text-secondary);
        margin: 0 0 20px 0;
        line-height: 1.45;
    }
    
    /* Section Heading - 16px/600 */
    h2 {
        font-size: 16px !important;
        font-weight: 600 !important;
        color: var(--text-primary) !important;
        margin: 0 0 16px 0 !important;
        line-height: 1.35 !important;
    }
    
    /* Subsection - 14px/500 */
    h3 {
        font-size: 14px !important;
        font-weight: 500 !important;
        color: var(--text-primary) !important;
        margin: 20px 0 12px 0 !important;
        line-height: 1.4 !important;
    }
    
    /* Sub-subsection - 13px/500 */
    h4 {
        font-size: 13px !important;
        font-weight: 500 !important;
        color: var(--text-secondary) !important;
        margin: 16px 0 8px 0 !important;
        line-height: 1.45 !important;
    }
    
    /* Body text */
    p, li {
        font-size: 13px;
        font-weight: 400;
        line-height: 1.45;
        color: var(--text-primary);
    }
    
    /* ============================================
       STATUS BADGES - Only for status
       ============================================ */
    .status-approved {
        display: inline-block;
        padding: 3px 8px;
        background: rgba(34, 197, 94, 0.12);
        border: 1px solid rgba(34, 197, 94, 0.25);
        color: var(--status-approved);
        font-size: 11px;
        font-weight: 600;
        text-transform: uppercase;
        border-radius: 2px;
    }
    
    .status-advisory {
        display: inline-block;
        padding: 3px 8px;
        background: rgba(234, 179, 8, 0.12);
        border: 1px solid rgba(234, 179, 8, 0.25);
        color: var(--status-advisory);
        font-size: 11px;
        font-weight: 600;
        text-transform: uppercase;
        border-radius: 2px;
    }
    
    .status-blocked {
        display: inline-block;
        padding: 3px 8px;
        background: rgba(239, 68, 68, 0.12);
        border: 1px solid rgba(239, 68, 68, 0.25);
        color: var(--status-blocked);
        font-size: 11px;
        font-weight: 600;
        text-transform: uppercase;
        border-radius: 2px;
    }
    
    /* ============================================
       CONTENT PANELS
       ============================================ */
    .info-box {
        background: var(--bg-surface);
        border-left: 3px solid var(--border-strong);
        padding: 12px 16px;
        margin: 8px 0;
        font-size: 13px;
        color: var(--text-primary);
    }
    
    .warning-box {
        background: rgba(234, 179, 8, 0.06);
        border-left: 3px solid var(--status-advisory);
        padding: 12px 16px;
        margin: 8px 0;
        font-size: 13px;
        color: var(--text-primary);
    }
    
    .error-box {
        background: rgba(239, 68, 68, 0.06);
        border-left: 3px solid var(--status-blocked);
        padding: 12px 16px;
        margin: 8px 0;
        font-size: 13px;
        color: var(--text-primary);
    }
    
    /* ============================================
       VERTEX PATH - Monospace
       ============================================ */
    .vertex-path {
        font-family: 'JetBrains Mono', monospace;
        font-size: 11px;
        line-height: 1.5;
        color: var(--text-secondary);
        background: var(--bg-surface);
        border: 1px solid var(--border-subtle);
        padding: 10px 14px;
        border-radius: 2px;
    }
    
    /* ============================================
       METRICS - Minimal
       ============================================ */
    [data-testid="stMetricValue"] {
        font-size: 20px !important;
        font-weight: 600 !important;
        color: var(--text-primary) !important;
    }
    
    [data-testid="stMetricLabel"] {
        font-size: 11px !important;
        font-weight: 400 !important;
        color: var(--text-muted) !important;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }
    
    /* ============================================
       EXPANDERS - Clean
       ============================================ */
    .streamlit-expanderHeader {
        font-size: 13px !important;
        font-weight: 500 !important;
        color: var(--text-primary) !important;
        background: var(--bg-surface) !important;
        border: 1px solid var(--border-subtle) !important;
        border-radius: 2px !important;
        padding: 10px 14px !important;
    }
    
    .streamlit-expanderContent {
        background: var(--bg-panel) !important;
        border: 1px solid var(--border-subtle) !important;
        border-top: none !important;
        padding: 16px !important;
    }
    
    /* ============================================
       BUTTONS - Neutral
       ============================================ */
    .stButton > button {
        font-size: 13px !important;
        font-weight: 500 !important;
        background: var(--bg-surface) !important;
        color: var(--text-primary) !important;
        border: 1px solid var(--border-default) !important;
        border-radius: 2px !important;
        padding: 8px 16px !important;
    }
    
    .stButton > button:hover {
        background: var(--bg-elevated) !important;
        border-color: var(--border-strong) !important;
    }
    
    /* ============================================
       INPUTS - Clean
       ============================================ */
    .stTextInput > div > div > input,
    .stSelectbox > div > div,
    .stTextArea textarea {
        font-size: 13px !important;
        background: var(--bg-surface) !important;
        border: 1px solid var(--border-default) !important;
        color: var(--text-primary) !important;
        border-radius: 2px !important;
    }
    
    /* ============================================
       FILE UPLOADER - Subtle
       ============================================ */
    [data-testid="stFileUploader"] {
        background: var(--bg-surface);
        border: 1px dashed var(--border-default);
        border-radius: 2px;
        padding: 16px;
    }
    
    [data-testid="stFileUploader"] label {
        font-size: 13px !important;
        color: var(--text-secondary) !important;
    }
    
    /* ============================================
       TABS - Minimal
       ============================================ */
    .stTabs [data-baseweb="tab-list"] {
        background: transparent;
        gap: 0;
        border-bottom: 1px solid var(--border-subtle);
    }
    
    .stTabs [data-baseweb="tab"] {
        font-size: 12px !important;
        font-weight: 500 !important;
        color: var(--text-muted) !important;
        padding: 10px 16px !important;
        background: transparent !important;
        border: none !important;
    }
    
    .stTabs [aria-selected="true"] {
        color: var(--text-primary) !important;
        border-bottom: 2px solid var(--text-primary) !important;
    }
    
    /* ============================================
       DATAFRAMES - Clean
       ============================================ */
    .stDataFrame {
        font-size: 12px !important;
    }
    
    /* ============================================
       ALERTS - Override Streamlit defaults
       ============================================ */
    .stAlert {
        background: var(--bg-surface) !important;
        border: 1px solid var(--border-subtle) !important;
        border-radius: 2px !important;
    }
    
    /* ============================================
       SCROLLBAR - Subtle
       ============================================ */
    ::-webkit-scrollbar {
        width: 6px;
        height: 6px;
    }
    
    ::-webkit-scrollbar-track {
        background: var(--bg-app);
    }
    
    ::-webkit-scrollbar-thumb {
        background: var(--border-default);
        border-radius: 3px;
    }
    
    ::-webkit-scrollbar-thumb:hover {
        background: var(--text-muted);
    }
    
    /* ============================================
       HIDE STREAMLIT BRANDING
       ============================================ */
    #MainMenu, footer, header {
        visibility: hidden;
    }
</style>
""", unsafe_allow_html=True)


def initialize_session_state():
    """Initialize session state variables."""
    if "project" not in st.session_state:
        st.session_state.project = None
    if "pipeline" not in st.session_state:
        st.session_state.pipeline = None
    if "current_tab" not in st.session_state:
        st.session_state.current_tab = "upload"


def render_header():
    """Render the main header."""
    st.markdown('<div class="main-header">Bridge</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="sub-header">CAD Analysis & Vertex BD Intelligence</div>',
        unsafe_allow_html=True
    )


def render_sidebar():
    """Render sidebar with navigation and info."""
    with st.sidebar:
        st.markdown("### Navigation")
        
        pages = {
            "Upload & Analyze": "upload",
            "Analysis Results": "results",
            "Visual PDF Analysis": "pdf_visual",
            "Execution Plan": "execution",
            "Authority Plan": "authority",
            "Compliance": "compliance",
            "Checklist": "checklist",
            "Schedules": "schedules",
            "Guidance": "guidance",
            "Validation": "validation",
        }
        
        for label, key in pages.items():
            if st.button(label, key=f"nav_{key}", use_container_width=True):
                st.session_state.current_tab = key
        
        st.markdown("---")
        st.markdown("### Status")
        
        if st.session_state.project:
            project = st.session_state.project
            col1, col2 = st.columns(2)
            with col1:
                st.metric("Walls", len(project.walls))
                st.metric("Doors", project.summary.doors)
            with col2:
                st.metric("Windows", project.summary.windows)
                st.metric("Warnings", len(project.warnings))


def _merge_pdf_into_project(project, pdf_extraction):
    """Merge PDF extraction data into CAD project analysis."""
    from src.models.cad_models import Opening, OpeningType
    
    # Merge metadata
    if pdf_extraction.wind_rating:
        setattr(project, 'wind_rating', pdf_extraction.wind_rating)
    if pdf_extraction.roof_pitch:
        setattr(project, 'roof_pitch', pdf_extraction.roof_pitch)
    if pdf_extraction.floor_height and project.floors:
        project.floors[0].height = pdf_extraction.floor_height
    if pdf_extraction.joinery_height:
        setattr(project, 'joinery_height', pdf_extraction.joinery_height)
    
    # Merge openings from PDF schedule if not in CAD
    existing_ids = {o.id for o in project.openings}
    
    for pdf_opening in pdf_extraction.openings:
        if pdf_opening.opening_id not in existing_ids:
            # Convert PDF opening to model Opening
            opening_type = OpeningType.WINDOW
            if pdf_opening.opening_type == "door":
                opening_type = OpeningType.DOOR_INTERNAL
            
            project.openings.append(Opening(
                id=pdf_opening.opening_id,
                opening_type=opening_type,
                width=pdf_opening.width,
                height=pdf_opening.height,
                sill_height=pdf_opening.sill_height or 0,
                header_height=(pdf_opening.sill_height or 0) + pdf_opening.height,
                parent_wall_id="",
            ))
    
    # Update summary counts
    project.summary.doors = sum(1 for o in project.openings if "door" in o.opening_type.value.lower())
    project.summary.windows = sum(1 for o in project.openings if "window" in o.opening_type.value.lower())
    
    return project

def render_upload_tab():
    """Render the file upload tab."""
    st.markdown("## Upload & Analyze")
    
    st.markdown("""
    Upload your files to begin the analysis. The system supports:
    - **CAD files** (DWG, DXF) - For geometry and wall data
    - **PDF plans** - For schedules, dimensions, and specifications
    
    You can upload either or both for a comprehensive analysis.
    """)
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("### CAD File")
        cad_file = st.file_uploader(
            "Choose a CAD file",
            type=["dwg", "dxf"],
            help="AutoCAD DWG or DXF file with wall geometry",
            key="cad_uploader"
        )
    
    with col2:
        st.markdown("### PDF Plans")
        pdf_file = st.file_uploader(
            "Choose PDF architectural plans",
            type=["pdf"],
            help="Architectural PDF with schedules, dimensions, specs",
            key="pdf_uploader"
        )
    
    project_name = st.text_input("Project Name (optional)", "")
    
    col1, col2, col3 = st.columns(3)
    with col1:
        analyze_button = st.button("Analyze Files", type="primary", use_container_width=True)
    with col2:
        demo_button = st.button("Load Demo Data", use_container_width=True)
    with col3:
        pdf_only = st.button("PDF Only Analysis", use_container_width=True)
    
    # PDF only analysis
    if pdf_only and pdf_file:
        with st.spinner("Analyzing PDF file..."):
            try:
                # Save PDF temporarily
                with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
                    tmp.write(pdf_file.read())
                    tmp_path = tmp.name
                
                # Parse PDF
                from src.parsers.pdf_parser import PDFArchitecturalParser
                
                parser = PDFArchitecturalParser()
                pdf_extraction = parser.parse(tmp_path)
                
                st.session_state.pdf_extraction = pdf_extraction
                
                # Show PDF results
                st.success(f"✅ PDF extraction complete!")
                st.markdown("### 📊 PDF Extraction Results")
                
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    st.metric("Pages", pdf_extraction.total_pages)
                with col2:
                    st.metric("Openings", len(pdf_extraction.openings))
                with col3:
                    st.metric("Dimensions", len(pdf_extraction.dimensions))
                with col4:
                    st.metric("Rooms", len(pdf_extraction.room_labels))
                
                # Display openings
                if pdf_extraction.openings:
                    st.markdown("#### 🚪 Door/Window Schedule")
                    opening_data = []
                    for o in pdf_extraction.openings:
                        opening_data.append({
                            "ID": o.opening_id,
                            "Type": o.opening_type.title(),
                            "Width (mm)": o.width,
                            "Height (mm)": o.height,
                            "Sill (mm)": o.sill_height or "-",
                            "Location": o.location or "-",
                        })
                    st.dataframe(opening_data, use_container_width=True)
                
                # Display metadata
                if pdf_extraction.wind_rating or pdf_extraction.roof_pitch:
                    st.markdown("#### 📋 Project Metadata")
                    meta_cols = st.columns(4)
                    with meta_cols[0]:
                        st.markdown(f"**Wind Rating:** {pdf_extraction.wind_rating or 'Not found'}")
                    with meta_cols[1]:
                        st.markdown(f"**Roof Pitch:** {pdf_extraction.roof_pitch or 'Not found'}")
                    with meta_cols[2]:
                        st.markdown(f"**Floor Height:** {int(pdf_extraction.floor_height) if pdf_extraction.floor_height else 'Not found'}mm")
                    with meta_cols[3]:
                        st.markdown(f"**Joinery Height:** {int(pdf_extraction.joinery_height) if pdf_extraction.joinery_height else 'Not found'}mm")
                
            except Exception as e:
                st.error(f"PDF analysis failed: {str(e)}")
                logger.error(f"PDF analysis error: {e}", exc_info=True)
    
    if analyze_button and (cad_file or pdf_file):
        with st.spinner("Analyzing files..."):
            try:
                project = None
                pdf_extraction = None
                
                # Analyze CAD file if provided
                if cad_file:
                    with tempfile.NamedTemporaryFile(delete=False, suffix=Path(cad_file.name).suffix) as tmp:
                        tmp.write(cad_file.read())
                        cad_path = tmp.name
                    
                    from src.pipeline import BridgeAnalysisPipeline
                    
                    pipeline = BridgeAnalysisPipeline()
                    project = pipeline.analyze(cad_path, project_name or cad_file.name)
                    st.session_state.pipeline = pipeline
                
                # Analyze PDF file if provided
                if pdf_file:
                    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
                        tmp.write(pdf_file.read())
                        pdf_path = tmp.name
                    
                    from src.parsers.pdf_parser import PDFArchitecturalParser
                    
                    parser = PDFArchitecturalParser()
                    pdf_extraction = parser.parse(pdf_path)
                    st.session_state.pdf_extraction = pdf_extraction
                    
                    # Merge PDF data into project if we have both
                    if project and pdf_extraction:
                        project = _merge_pdf_into_project(project, pdf_extraction)
                
                if project:
                    st.session_state.project = project
                    st.session_state.current_tab = "results"
                    st.success("✅ Analysis complete!")
                    st.rerun()
                elif pdf_extraction:
                    st.success("✅ PDF analysis complete! Upload a CAD file for full geometry analysis.")
                
            except Exception as e:
                st.error(f"Analysis failed: {str(e)}")
                logger.error(f"Analysis error: {e}", exc_info=True)
    
    if demo_button:
        with st.spinner("Loading demo data..."):
            try:
                # Create demo project with sample data
                from src.models.cad_models import (
                    ProjectAnalysis, ProjectSummary, Wall, WallType,
                    Opening, OpeningType, Point2D, ValidationWarning, WarningSeverity
                )
                
                # Sample walls
                walls = [
                    Wall(
                        id="W1", start_point=Point2D(0, 0), end_point=Point2D(10000, 0),
                        thickness=90, height=2700, wall_type=WallType.EXTERNAL, bmt=0.75, layer="A-WALL"
                    ),
                    Wall(
                        id="W2", start_point=Point2D(10000, 0), end_point=Point2D(10000, 8000),
                        thickness=90, height=2700, wall_type=WallType.EXTERNAL, bmt=0.75, layer="A-WALL"
                    ),
                    Wall(
                        id="W3", start_point=Point2D(10000, 8000), end_point=Point2D(0, 8000),
                        thickness=90, height=2700, wall_type=WallType.EXTERNAL, bmt=0.75, layer="A-WALL"
                    ),
                    Wall(
                        id="W4", start_point=Point2D(0, 8000), end_point=Point2D(0, 0),
                        thickness=90, height=2700, wall_type=WallType.EXTERNAL, bmt=0.75, layer="A-WALL"
                    ),
                    Wall(
                        id="W5", start_point=Point2D(0, 4000), end_point=Point2D(5000, 4000),
                        thickness=70, height=2655, wall_type=WallType.INTERNAL_NON_LOAD_BEARING, bmt=0.55, layer="A-WALL-INT"
                    ),
                ]
                
                # Sample openings
                openings = [
                    Opening(
                        id="D1", opening_type=OpeningType.DOOR_EXTERNAL, width=923, height=2160,
                        sill_height=0, header_height=2130, parent_wall_id="W1"
                    ),
                    Opening(
                        id="D2", opening_type=OpeningType.DOOR_INTERNAL, width=873, height=2160,
                        sill_height=0, header_height=2130, parent_wall_id="W5"
                    ),
                    Opening(
                        id="WIN1", opening_type=OpeningType.WINDOW, width=1200, height=1400,
                        sill_height=870, header_height=2130, parent_wall_id="W2"
                    ),
                    Opening(
                        id="WIN2", opening_type=OpeningType.WINDOW, width=1800, height=1000,
                        sill_height=1100, header_height=2130, parent_wall_id="W3"
                    ),
                ]
                
                # Create project
                project = ProjectAnalysis(
                    project_id="DEMO_001",
                    project_name="Demo Project",
                    walls=walls,
                    openings=openings,
                    source_files=["demo.dxf"],
                )
                
                # Update summary
                project.summary = ProjectSummary(
                    external_walls=4,
                    internal_lb_walls=0,
                    internal_nlb_walls=1,
                    doors=2,
                    windows=2,
                )
                
                # Add sample warnings
                project.warnings = [
                    ValidationWarning(
                        id="info_1", severity=WarningSeverity.INFO, category="dimension",
                        message="90mm wall W1: SF 89mm profile creates 1mm gap"
                    ),
                    ValidationWarning(
                        id="warn_1", severity=WarningSeverity.WARNING, category="structure",
                        message="No internal load-bearing walls detected"
                    ),
                ]
                
                # Create mock pipeline
                from src.pipeline import BridgeAnalysisPipeline
                pipeline = BridgeAnalysisPipeline("DEMO_001")
                pipeline._project = project
                
                # Generate checklist
                from src.vertex.checklist_generator import ChecklistGenerator
                checklist_gen = ChecklistGenerator(project)
                pipeline._checklist = checklist_gen.generate()
                
                # Generate schedules
                from src.vertex.schedule_generator import ScheduleGenerator
                schedule_gen = ScheduleGenerator(project)
                pipeline._schedules = schedule_gen.generate_all_schedules()
                
                st.session_state.project = project
                st.session_state.pipeline = pipeline
                st.session_state.current_tab = "results"
                
                st.success("✅ Demo data loaded!")
                st.rerun()
                
            except Exception as e:
                st.error(f"Failed to load demo: {str(e)}")
                logger.error(f"Demo load error: {e}", exc_info=True)


def render_pdf_visual_tab():
    """Render the Enhanced Visual PDF Analysis tab with 8-step engineering protocol."""
    st.markdown("## 📑 Enhanced Visual PDF Architectural Analysis")
    
    st.markdown("""
    **True Visual Perception Engine** — Analyzes architectural PDFs as drawing sets
    using PyMuPDF (rendering), pdfplumber (schedules), and engineering-grade assessment.
    
    8-Step Analysis Protocol with explicit confidence ratings.
    """)
    
    # File uploader
    pdf_file = st.file_uploader(
        "Upload Architectural PDF",
        type=["pdf"],
        help="Upload floor plans, elevations, sections, or schedules",
        key="enhanced_pdf_uploader"
    )
    
    if st.button("🔍 Perform Enhanced Visual Analysis", type="primary") and pdf_file:
        with st.spinner("Performing 8-step engineering analysis..."):
            try:
                # Save PDF temporarily
                with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
                    tmp.write(pdf_file.read())
                    tmp_path = tmp.name
                
                from src.parsers.enhanced_pdf_analyzer import (
                    EnhancedVisualPDFAnalyzer, Verdict, Confidence
                )
                
                analyzer = EnhancedVisualPDFAnalyzer()
                report = analyzer.analyze(tmp_path)
                
                st.session_state.enhanced_pdf_report = report
                st.success("✅ Enhanced visual analysis complete!")
                
            except Exception as e:
                st.error(f"Analysis failed: {str(e)}")
                logger.error(f"Enhanced PDF analysis error: {e}", exc_info=True)
                return
    
    # Check for results
    if "enhanced_pdf_report" not in st.session_state:
        st.info("Upload a PDF and click 'Perform Enhanced Visual Analysis' to begin.")
        return
    
    report = st.session_state.enhanced_pdf_report
    from src.parsers.enhanced_pdf_analyzer import Verdict, Confidence, ScheduleLinkage
    
    # =========================================================================
    # STEP 8: FINAL VERDICT (shown first for immediate clarity)
    # =========================================================================
    verdict_config = {
        Verdict.SUFFICIENT: ("🟢", "success", "PDF IS SUFFICIENT FOR GEOMETRIC MODELING"),
        Verdict.INTENT_ONLY: ("🟡", "warning", "PDF IS USABLE FOR INTENT ONLY – CAD REQUIRED"),
        Verdict.NOT_RELIABLE: ("🔴", "error", "PDF IS NOT RELIABLE WITHOUT CAD FILES"),
    }
    
    icon, alert_type, verdict_text = verdict_config.get(
        report.verdict, ("⚪", "info", "UNKNOWN")
    )
    
    if alert_type == "success":
        st.success(f"{icon} **{verdict_text}**")
    elif alert_type == "warning":
        st.warning(f"{icon} **{verdict_text}**")
    else:
        st.error(f"{icon} **{verdict_text}**")
    
    # Show verdict explanation in a nice box
    st.code(report.verdict_explanation, language=None)
    
    st.divider()
    
    # =========================================================================
    # STEP 1: DRAWING SET VISUAL INVENTORY
    # =========================================================================
    with st.expander("📄 STEP 1: Drawing Set Visual Inventory", expanded=True):
        st.markdown(f"**Total Pages:** {report.total_pages}")
        
        if report.drawings:
            drawing_data = []
            for d in report.drawings:
                drawing_data.append({
                    "Page": d.page,
                    "Title": d.title[:40] if len(d.title) > 40 else d.title,
                    "Type": d.drawing_type.replace("_", " ").title(),
                    "Scale": d.scale,
                    "Suitability": d.suitability,
                    "Dims": "✓" if d.has_dimensions else "—",
                })
            st.dataframe(drawing_data, use_container_width=True)
        else:
            st.warning("No drawings identified")
    
    # =========================================================================
    # STEP 2: FLOOR PLAN VISUAL ANALYSIS
    # =========================================================================
    with st.expander("📐 STEP 2: Visual Element Identification"):
        if report.elements:
            conf_icons = {
                Confidence.VERIFIED: "🟢 Verified",
                Confidence.PARTIAL: "🟡 Partial",
                Confidence.UNCERTAIN: "🔴 Uncertain",
            }
            
            for elem in report.elements:
                icon = conf_icons.get(elem.confidence, "⚪")
                tag_str = f" **[{elem.tag}]**" if elem.tag else ""
                st.markdown(f"**{elem.element_type.replace('_', ' ').title()}**{tag_str} — {icon}")
                st.caption(f"📍 {elem.location}: {elem.description[:80]}")
        else:
            st.warning("No architectural elements identified in text")
    
    # =========================================================================
    # STEP 3: DIMENSIONS & SCALE VERIFICATION
    # =========================================================================
    with st.expander("📏 STEP 3: Dimensions & Scale Verification"):
        if report.dimensions:
            dim = report.dimensions
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("Dimensions Found", dim.dimension_count)
            with col2:
                st.metric("Units", dim.units or "Unknown")
            with col3:
                st.metric("Scale", dim.scale_noted or "Not noted")
            with col4:
                st.metric("Type", dim.dimension_type or "Unknown")
            
            if dim.do_not_scale_warning:
                st.error("⚠️ **DO NOT SCALE** warning detected!")
            
            if dim.sample_dimensions:
                st.markdown("**Sample Dimensions:** " + ", ".join(dim.sample_dimensions[:8]))
            
            if dim.missing_critical:
                st.markdown("**⚠️ Missing Critical:**")
                for m in dim.missing_critical:
                    st.markdown(f"- {m}")
    
    # =========================================================================
    # STEP 4: SCHEDULE EXTRACTION & LINKING
    # =========================================================================
    with st.expander("🗂️ STEP 4: Schedule Extraction & Linking"):
        st.markdown(f"**Summary:** {report.schedule_summary}")
        
        if report.schedules:
            linkage_icons = {
                ScheduleLinkage.CLEAR: "🟢 Clear",
                ScheduleLinkage.PARTIAL: "🟡 Partial",
                ScheduleLinkage.UNCLEAR: "🔴 Unclear",
            }
            
            schedule_data = []
            for s in report.schedules:
                schedule_data.append({
                    "ID": s.entry_id,
                    "Type": s.entry_type.title(),
                    "W×H": f"{s.width}×{s.height}" if s.width else "—",
                    "Description": s.description[:25] if s.description else "—",
                    "Linkage": linkage_icons.get(s.linkage, "?"),
                    "On Plan": "✓" if s.found_on_plan else "—",
                })
            st.dataframe(schedule_data, use_container_width=True)
        else:
            st.warning("No door/window schedules extracted")
    
    # =========================================================================
    # STEP 5: SECTIONS & ELEVATIONS
    # =========================================================================
    with st.expander("🏗️ STEP 5: Sections & Elevations"):
        if report.section_data:
            sec = report.section_data
            col1, col2 = st.columns(2)
            
            with col1:
                st.markdown("**Ceiling Heights:**")
                if sec.ceiling_heights:
                    for h in sec.ceiling_heights:
                        st.markdown(f"- {h}")
                else:
                    st.caption("Not dimensioned")
            
            with col2:
                st.markdown("**Floor-to-Floor:**")
                if sec.floor_to_floor:
                    for h in sec.floor_to_floor:
                        st.markdown(f"- {h}")
                else:
                    st.caption("Not dimensioned")
            
            st.markdown(f"**Roof Pitch:** {sec.roof_pitch or 'Not noted'}")
            st.markdown(f"**Truss Shown:** {'✓ Yes' if sec.truss_shown else '— No'}")
    
    # =========================================================================
    # STEP 6: CONFIDENCE MATRIX
    # =========================================================================
    with st.expander("📊 STEP 6: CAD Readiness & Confidence Matrix", expanded=True):
        if report.confidence:
            conf = report.confidence
            conf_icons = {
                Confidence.VERIFIED: "🟢 Verified",
                Confidence.PARTIAL: "🟡 Partial",
                Confidence.UNCERTAIN: "🔴 Uncertain",
            }
            
            matrix_data = [
                {"Category": "Wall Locations", "Confidence": conf_icons.get(conf.wall_locations, "?")},
                {"Category": "Wall Thickness", "Confidence": conf_icons.get(conf.wall_thickness, "?")},
                {"Category": "Wall Heights", "Confidence": conf_icons.get(conf.wall_heights, "?")},
                {"Category": "Door Sizes", "Confidence": conf_icons.get(conf.door_sizes, "?")},
                {"Category": "Window Sizes", "Confidence": conf_icons.get(conf.window_sizes, "?")},
                {"Category": "Floor Levels", "Confidence": conf_icons.get(conf.floor_levels, "?")},
                {"Category": "Structural System", "Confidence": conf_icons.get(conf.structural_system, "?")},
                {"Category": "Truss Geometry", "Confidence": conf_icons.get(conf.truss_geometry, "?")},
            ]
            st.dataframe(matrix_data, use_container_width=True)
    
    # =========================================================================
    # STEP 7: HALLUCINATION RISK ANALYSIS
    # =========================================================================
    with st.expander("⚠️ STEP 7: Hallucination Risk Analysis", expanded=True):
        if report.risks:
            for risk in report.risks:
                cad_tag = " 🔧 **CAD REQUIRED**" if risk.requires_cad else ""
                st.markdown(f"**{risk.category}**{cad_tag}")
                st.caption(risk.risk_description)
        else:
            st.info("No specific hallucination risks identified")
    
    # =========================================================================
    # METADATA
    # =========================================================================
    with st.expander("ℹ️ Analysis Metadata"):
        st.markdown(f"- **Analyzed:** {report.analyzed_at}")
        st.markdown(f"- **Analyzer Version:** {report.analyzer_version}")
        st.markdown(f"- **File:** {report.file_path}")

def render_results_tab():
    """Render analysis results tab."""
    if not st.session_state.project:
        st.info("No project analyzed yet. Please upload a file first.")
        return
    
    project = st.session_state.project
    
    st.markdown("## 📊 Analysis Results")
    st.markdown(f"**Project:** {project.project_name} (`{project.project_id}`)")
    
    # Summary metrics
    st.markdown("### Summary")
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        st.metric("External Walls", project.summary.external_walls)
    with col2:
        st.metric("Internal LB", project.summary.internal_lb_walls)
    with col3:
        st.metric("Internal NLB", project.summary.internal_nlb_walls)
    with col4:
        st.metric("Doors", project.summary.doors)
    with col5:
        st.metric("Windows", project.summary.windows)
    
    # Walls table
    st.markdown("### Walls")
    if project.walls:
        wall_data = []
        for wall in project.walls:
            wall_data.append({
                "ID": wall.id,
                "Type": wall.wall_type.value,
                "Thickness": f"{wall.thickness}mm",
                "Height": f"{wall.height}mm",
                "Length": f"{wall.length:.0f}mm",
                "BMT": wall.bmt,
                "Layer": wall.layer,
            })
        st.dataframe(wall_data, use_container_width=True)
    
    # Openings table
    st.markdown("### Openings")
    if project.openings:
        opening_data = []
        for opening in project.openings:
            opening_data.append({
                "ID": opening.id,
                "Type": opening.opening_type.value,
                "Width": f"{opening.width}mm",
                "Height": f"{opening.height}mm",
                "Sill": f"{opening.sill_height}mm",
                "Header": f"{opening.header_height}mm",
                "Wall": opening.parent_wall_id,
            })
        st.dataframe(opening_data, use_container_width=True)


def render_checklist_tab():
    """Render checklist tab."""
    if not st.session_state.pipeline or not st.session_state.pipeline.checklist:
        st.info("No checklist available. Please analyze a file first.")
        return
    
    checklist = st.session_state.pipeline.checklist
    
    st.markdown("## 📋 Vertex BD Checklist")
    
    # Progress
    progress = checklist.progress_percent
    st.progress(progress / 100)
    st.markdown(f"**Progress:** {progress:.0f}% ({len(checklist.get_completed())}/{len(checklist.items)} items)")
    
    # Filter
    show_completed = st.checkbox("Show completed items", value=False)
    
    # Checklist items
    for item in checklist.items:
        if not show_completed and item.status.value == "completed":
            continue
        
        with st.expander(f"Step {item.step_number}: {item.title}", expanded=False):
            st.markdown(f"**{item.description}**")
            
            if item.vertex_path:
                st.markdown(f'<div class="vertex-path">📍 {item.vertex_path}</div>', unsafe_allow_html=True)
            
            if item.inputs:
                st.markdown("**Project Values:**")
                for key, value in item.inputs.items():
                    st.markdown(f"- `{key}`: {value}")
            
            if item.common_mistakes:
                st.markdown("**⚠️ Common Mistakes:**")
                for mistake in item.common_mistakes:
                    st.markdown(f"- {mistake}")
            
            if item.notes:
                st.markdown("**📝 Notes:**")
                for note in item.notes:
                    st.markdown(f"- {note}")
            
            # Mark complete button
            if st.button(f"✅ Mark Complete", key=f"complete_{item.id}"):
                from src.vertex.checklist_generator import ChecklistStatus
                item.status = ChecklistStatus.COMPLETED
                st.rerun()


def render_schedules_tab():
    """Render schedules tab."""
    if not st.session_state.pipeline or not st.session_state.pipeline.schedules:
        st.info("No schedules available. Please analyze a file first.")
        return
    
    schedules = st.session_state.pipeline.schedules
    
    st.markdown("## 📐 Element Schedules")
    st.markdown("Query CAD data without reopening files.")
    
    schedule_tabs = st.tabs(["Walls", "Doors", "Windows", "Trusses", "Panels"])
    
    schedule_keys = ["walls", "doors", "windows", "trusses", "panels"]
    
    for tab, key in zip(schedule_tabs, schedule_keys):
        with tab:
            if key in schedules:
                schedule = schedules[key]
                data = schedule.to_table()
                if data:
                    st.dataframe(data, use_container_width=True)
                    
                    # Download button
                    import json
                    st.download_button(
                        f"📥 Download {key.title()} CSV",
                        data="\n".join([",".join(str(v) for v in row.values()) for row in data]),
                        file_name=f"{key}_schedule.csv",
                        mime="text/csv"
                    )
                else:
                    st.info(f"No {key} data available.")


def render_guidance_tab():
    """Render step-by-step guidance tab with all 33 steps."""
    if not st.session_state.project:
        st.info("No project analyzed yet. Please upload a file first.")
        return
    
    st.markdown("## 🎯 Step-by-Step Vertex BD Guidance")
    st.markdown("""
    Complete workflow from the **Vertex Master Guide**, customized with your project values.
    Follow these steps in order to model your project in Vertex BD.
    """)
    
    from src.vertex.guidance_generator import GuidanceGenerator
    from src.vertex.knowledge_processor import get_knowledge_base
    
    kb = get_knowledge_base()
    generator = GuidanceGenerator(st.session_state.project)
    project = st.session_state.project
    
    # Quick nav - group steps by phase
    st.markdown("### Quick Navigation")
    phases = {
        "🚀 Setup (1-5)": list(range(1, 6)),
        "🧱 Walls (6-8)": list(range(6, 9)),
        "🚪 Openings (9-10)": list(range(9, 11)),
        "🏠 Roof (11-13)": list(range(11, 14)),
        "🔩 Structure (14-15)": list(range(14, 16)),
        "📦 Panels (16-27)": list(range(16, 28)),
        "📄 Finalize (28-33)": list(range(28, 34)),
    }
    
    filter_phase = st.selectbox(
        "Show Phase",
        options=["All Steps"] + list(phases.keys()),
        index=0
    )
    
    # Determine which steps to show
    if filter_phase == "All Steps":
        steps_to_show = list(range(1, 34))
    else:
        steps_to_show = phases[filter_phase]
    
    st.markdown("---")
    
    # Project summary box
    st.markdown("### 📊 Your Project at a Glance")
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("External Walls", project.summary.external_walls)
    with col2:
        st.metric("Internal Walls", project.summary.internal_lb_walls + project.summary.internal_nlb_walls)
    with col3:
        st.metric("Doors", project.summary.doors)
    with col4:
        st.metric("Windows", project.summary.windows)
    
    st.markdown("---")
    
    # Show each step
    for step_num in steps_to_show:
        kb_step = kb.get_step(step_num)
        guidance = generator.get_step_guidance(step_num)
        
        if not kb_step and not guidance:
            continue
        
        # Determine step title
        title = kb_step.title if kb_step else (guidance.title if guidance else f"Step {step_num}")
        
        # Use different colors for different phases
        if step_num <= 5:
            icon = "🚀"
        elif step_num <= 8:
            icon = "🧱"
        elif step_num <= 10:
            icon = "🚪"
        elif step_num <= 13:
            icon = "🏠"
        elif step_num <= 15:
            icon = "🔩"
        elif step_num <= 27:
            icon = "📦"
        else:
            icon = "📄"
        
        with st.expander(f"{icon} **Step {step_num}: {title}**", expanded=False):
            # Why this step
            if guidance and guidance.reason:
                st.markdown("#### 💡 Why")
                st.markdown(f'<div class="info-box">{guidance.reason}</div>', unsafe_allow_html=True)
            
            # Vertex BD Navigation
            if guidance and (guidance.vertex_module or guidance.vertex_path):
                st.markdown("#### 📍 Vertex BD Path")
                path_text = f"{guidance.vertex_module}"
                if guidance.vertex_path:
                    path_text += f" >> {guidance.vertex_path}"
                st.markdown(f'<div class="vertex-path">{path_text}</div>', unsafe_allow_html=True)
            
            # Project-specific values for this step
            if guidance and guidance.project_values:
                st.markdown("#### 📊 Your Project Values")
                value_cols = st.columns(min(len(guidance.project_values), 4))
                for i, (key, value) in enumerate(guidance.project_values.items()):
                    with value_cols[i % len(value_cols)]:
                        st.metric(key.replace("_", " ").title(), value)
            
            # Detailed actions from the guide
            if kb_step and kb_step.actions:
                st.markdown("#### 📝 Detailed Steps")
                for i, action in enumerate(kb_step.actions, 1):
                    st.markdown(f"**{i}.** {action.description}")
                    if action.vertex_path and ">>" in action.vertex_path:
                        st.markdown(f"   *Path: `{action.vertex_path}`*")
                    if action.notes:
                        for note in action.notes:
                            st.markdown(f"   ⚠️ *{note}*")
            
            # Alternative substeps from guidance generator
            elif guidance and guidance.substeps:
                st.markdown("#### 📝 Detailed Steps")
                for i, substep in enumerate(guidance.substeps, 1):
                    st.markdown(f"**{i}.** {substep}")
            
            # Settings if available
            if guidance and guidance.settings:
                st.markdown("#### ⚙️ Settings")
                for key, value in guidance.settings.items():
                    st.markdown(f"- **{key.replace('_', ' ').title()}**: `{value}`")
            
            # Notes from the guide
            if kb_step and kb_step.notes:
                st.markdown("#### 📌 Notes")
                for note in kb_step.notes:
                    st.markdown(f'<div class="info-box">📝 {note}</div>', unsafe_allow_html=True)
            
            # Common mistakes
            mistakes = []
            if kb_step and kb_step.common_mistakes:
                mistakes.extend(kb_step.common_mistakes)
            if guidance and guidance.common_mistakes:
                mistakes.extend(guidance.common_mistakes)
            
            if mistakes:
                st.markdown("#### ⚠️ Common Mistakes to Avoid")
                for mistake in set(mistakes):  # Remove duplicates
                    st.markdown(f'<div class="warning-box">❌ {mistake}</div>', unsafe_allow_html=True)
            
            # Step description (summary)
            if kb_step and kb_step.description and len(kb_step.description) > 50:
                with st.expander("📖 Full Description from Guide"):
                    st.text(kb_step.description[:1000])
    
    # Completion reminder
    st.markdown("---")
    st.success("💡 **Tip:** Work through each step in order. Check off completed items in the Checklist tab.")


def render_execution_tab():
    """Render the project-specific execution plan tab."""
    if not st.session_state.project:
        st.info("No project analyzed yet. Please upload a file first.")
        return
    
    st.markdown("## Execution Plan")
    st.markdown("""
    Steps filtered for this project analysis.
    """)
    
    from src.vertex.execution_planner import ExecutionPlanner, StepRelevance
    from src.pipeline_guard import PipelineDependencyError
    
    project = st.session_state.project
    
    # Try to generate plan, catch pipeline dependency errors
    try:
        planner = ExecutionPlanner(project)
        plan = planner.generate_plan()
    except PipelineDependencyError as e:
        # Display user-friendly error from pipeline guard
        st.error(f"🔴 **{e.dependency_name}**")
        st.warning(f"📋 **Issue:** {e.failure_reason}")
        st.info(f"💡 **Suggested Action:** {e.user_action}")
        if e.missing_fields:
            st.markdown("**Missing Data:**")
            for field in e.missing_fields:
                st.markdown(f"- {field}")
        return
    
    # Show confidence badge if available
    if hasattr(plan, 'overall_confidence'):
        from src.models.analysis_result import ConfidenceLevel
        if plan.overall_confidence == ConfidenceLevel.PARTIAL:
            st.warning("⚠️ **Advisory Mode:** Analysis from PDF only - verify with CAD files for production")
        elif plan.overall_confidence == ConfidenceLevel.VERIFIED:
            st.success("✅ **Verified:** CAD-based analysis with high confidence")
    
    # Summary metrics
    st.markdown("### Summary")
    col1, col2, col3, col4, col5 = st.columns(5)
    with col1:
        st.metric("Active Steps", plan.summary.get("total_steps", 0))
    with col2:
        st.metric("Skipped", plan.summary.get("skipped_steps", 0))
    with col3:
        st.metric("Walls", plan.summary.get("walls", 0))
    with col4:
        st.metric("Doors", plan.summary.get("doors", 0))
    with col5:
        st.metric("Windows", plan.summary.get("windows", 0))
    
    # Show advisory count if present
    advisory_count = plan.summary.get("advisory_steps", 0)
    if advisory_count > 0:
        st.info(f"⚠️ {advisory_count} steps are **advisory only** due to partial confidence")
    
    st.markdown("---")
    
    # Option to show/hide skipped steps
    show_skipped = st.checkbox("Show skipped steps", value=False)
    
    if plan.skipped_steps and show_skipped:
        st.markdown("### Skipped Steps")
        st.markdown(f"The following steps are not applicable: **{', '.join(map(str, plan.skipped_steps))}**")
        st.markdown("---")
    
    # Display each step
    st.markdown("### Steps")
    
    for step in plan.steps:
        # Color-code by relevance
        if step.relevance == StepRelevance.REQUIRED:
            badge = "🔴"  # Required
        elif step.relevance == StepRelevance.DETECTED:
            badge = "🟢"  # Based on detected elements
        else:
            badge = "🟡"  # Conditional
        
        # Add advisory indicator
        step_label = f"{badge} **Step {step.step_number}: {step.action}**"
        if hasattr(step, 'is_advisory') and step.is_advisory:
            step_label += " ⚠️ ADVISORY"
        
        with st.expander(step_label, expanded=False):
            # Advisory warning if applicable
            if hasattr(step, 'is_advisory') and step.is_advisory:
                st.caption(step.confidence_note if hasattr(step, 'confidence_note') else "Advisory only - verify before use")
            
            # Vertex Path
            st.markdown("#### Vertex Path")
            st.markdown(f'<div class="vertex-path">{step.vertex_path}</div>', unsafe_allow_html=True)
            
            # Reason (linked to project data)
            st.markdown("#### Reason")
            st.markdown(f'<div class="info-box">{step.reason}</div>', unsafe_allow_html=True)
            
            # Project-specific values
            if step.project_values:
                st.markdown("#### Values")
                value_cols = st.columns(min(len(step.project_values), 4))
                for i, (key, value) in enumerate(step.project_values.items()):
                    with value_cols[i % len(value_cols)]:
                        st.metric(key.replace("_", " ").title(), value)
            
            # Substeps
            if step.substeps:
                st.markdown("#### Procedure")
                for i, substep in enumerate(step.substeps, 1):
                    st.markdown(f"**{i}.** {substep}")
            
            # Settings
            if step.settings:
                st.markdown("#### Settings")
                for key, value in step.settings.items():
                    st.markdown(f"- **{key.replace('_', ' ').title()}**: `{value}`")
            
            # Common mistakes
            if step.common_mistakes:
                st.markdown("#### Common Errors")
                for mistake in step.common_mistakes:
                    st.markdown(f'<div class="warning-box">❌ {mistake}</div>', unsafe_allow_html=True)
    
    # Export option
    st.markdown("---")
    st.markdown("### Export")
    
    # Generate markdown export
    export_md = f"# Vertex BD Execution Plan\n\n"
    export_md += f"**Project:** {plan.project_name} ({plan.project_id})\n\n"
    export_md += f"**Active Steps:** {plan.summary.get('total_steps', 0)}\n\n"
    
    for step in plan.steps:
        export_md += f"## Step {step.step_number}: {step.action}\n\n"
        export_md += f"**Path:** {step.vertex_path}\n\n"
        export_md += f"**Reason:** {step.reason}\n\n"
        if step.project_values:
            export_md += "**Project Values:**\n"
            for k, v in step.project_values.items():
                export_md += f"- {k}: {v}\n"
            export_md += "\n"
        if step.substeps:
            export_md += "**Steps:**\n"
            for i, s in enumerate(step.substeps, 1):
                export_md += f"{i}. {s}\n"
            export_md += "\n"
        export_md += "---\n\n"
    
    st.download_button(
        "📄 Download Execution Plan (Markdown)",
        data=export_md,
        file_name=f"{plan.project_id}_execution_plan.md",
        mime="text/markdown"
    )


def render_authority_tab():
    """Render the Vertex BD Procedural Authority Plan tab."""
    if not st.session_state.project:
        st.info("No project analyzed yet. Please upload a file first.")
        return
    
    st.markdown("## Authority Plan")
    st.markdown("""
    Validated against the Vertex Master Guide.
    """)
    
    from src.vertex.execution_planner import ExecutionPlanner
    from src.vertex.procedural_authority import ProceduralAuthority
    from src.pipeline_guard import PipelineDependencyError
    
    project = st.session_state.project
    
    # Generate plans with pipeline guard error handling
    try:
        planner = ExecutionPlanner(project)
        execution_plan = planner.generate_plan()
        
        authority = ProceduralAuthority(project, execution_plan)
        auth_plan = authority.generate_authority_plan()
    except PipelineDependencyError as e:
        # Display user-friendly error from pipeline guard
        st.error(f"🔴 **{e.dependency_name}**")
        st.warning(f"📋 **Issue:** {e.failure_reason}")
        st.info(f"💡 **Suggested Action:** {e.user_action}")
        if e.missing_fields:
            st.markdown("**Missing Data:**")
            for field in e.missing_fields:
                st.markdown(f"- {field}")
        return
    
    # Show confidence badge if available
    if hasattr(auth_plan, 'overall_confidence'):
        from src.models.analysis_result import ConfidenceLevel
        if auth_plan.overall_confidence == ConfidenceLevel.PARTIAL:
            st.warning("⚠️ **Advisory Mode:** These instructions are derived from PDF analysis - verify with CAD files")
        elif auth_plan.overall_confidence == ConfidenceLevel.VERIFIED:
            st.success("✅ **Verified:** CAD-based analysis - instructions are authoritative")
    
    # Order corrections alert
    if auth_plan.order_corrections:
        st.markdown("### Order Corrections")
        for correction in auth_plan.order_corrections:
            st.markdown(f'<div class="warning-box">{correction}</div>', unsafe_allow_html=True)
        st.markdown("---")
    
    # Summary
    st.markdown("### Summary")
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Steps", len(auth_plan.steps))
    with col2:
        st.metric("Walls", auth_plan.total_wall_count)
    with col3:
        st.metric("Openings", auth_plan.total_opening_count)
    with col4:
        # Show advisory count if present
        advisory_count = len(auth_plan.advisory_steps) if hasattr(auth_plan, 'advisory_steps') else 0
        if advisory_count > 0:
            st.metric("Status", f"⚠️ {advisory_count} Advisory")
        else:
            st.metric("Status", "VERIFIED")
    
    st.markdown("---")
    
    # Display each authority step
    for step in auth_plan.steps:
        # Step 0 gets special treatment
        if step.step_number == 0:
            icon = "🚀"
            expander_class = "startup"
        else:
            icon = "🔒"
            expander_class = "locked"
        
        with st.expander(f"{icon} **Step {step.step_number}: {step.action}**", expanded=(step.step_number == 0)):
            # Source reference
            if step.source_reference:
                st.caption(f"📚 {step.source_reference}")
            
            # Vertex Path (EXACT)
            st.markdown("#### 📍 Vertex BD Path (EXACT)")
            path_lines = step.vertex_path.split('\n')
            for line in path_lines:
                st.markdown(f'<div class="vertex-path">{line}</div>', unsafe_allow_html=True)
            
            # Vertex-specific reason
            st.markdown("#### 💡 Why This Step (Vertex Logic)")
            st.markdown(f'<div class="info-box">{step.reason_vertex}</div>', unsafe_allow_html=True)
            
            # Project-specific values
            if step.project_values:
                st.markdown("#### 📊 Your Project Values")
                value_cols = st.columns(min(len(step.project_values), 3))
                for i, (key, value) in enumerate(step.project_values.items()):
                    with value_cols[i % len(value_cols)]:
                        st.metric(key.replace("_", " ").title(), value)
            
            # Substeps
            if step.substeps:
                st.markdown("#### 📝 Procedure")
                for i, substep in enumerate(step.substeps, 1):
                    st.markdown(f"**{i}.** {substep}")
            
            # Settings
            if step.settings:
                st.markdown("#### ⚙️ Vertex Settings")
                for key, value in step.settings.items():
                    st.markdown(f"- **{key.replace('_', ' ').title()}**: `{value}`")
            
            # Common mistakes
            if step.common_mistakes:
                st.markdown("#### ⚠️ Common Vertex BD Mistakes")
                for mistake in step.common_mistakes:
                    st.markdown(f'<div class="warning-box">❌ {mistake}</div>', unsafe_allow_html=True)
            
            # Warnings
            if step.warnings:
                st.markdown("#### 🚨 Warnings")
                for warning in step.warnings:
                    st.error(warning)
    
    # Export
    st.markdown("---")
    st.markdown("### 📥 Export Authority Plan")
    
    # Generate markdown export
    export_md = f"# Vertex BD Authority Plan - LOCKED\n\n"
    export_md += f"**Project:** {auth_plan.project_name} ({auth_plan.project_id})\n\n"
    export_md += f"**Total Steps:** {len(auth_plan.steps)}\n\n"
    export_md += f"**Status:** 🔒 LOCKED - Validated against Vertex Master Guide\n\n"
    
    if auth_plan.order_corrections:
        export_md += "## ⚠️ Order Corrections Applied\n\n"
        for correction in auth_plan.order_corrections:
            export_md += f"- {correction}\n"
        export_md += "\n"
    
    export_md += "---\n\n"
    
    for step in auth_plan.steps:
        export_md += f"## Step {step.step_number}: {step.action}\n\n"
        export_md += f"**Source:** {step.source_reference}\n\n"
        export_md += f"### Vertex Path\n```\n{step.vertex_path}\n```\n\n"
        export_md += f"### Vertex Logic\n{step.reason_vertex}\n\n"
        
        if step.project_values:
            export_md += "### Project Values\n"
            for k, v in step.project_values.items():
                export_md += f"- **{k}**: {v}\n"
            export_md += "\n"
        
        if step.substeps:
            export_md += "### Procedure\n"
            for i, s in enumerate(step.substeps, 1):
                export_md += f"{i}. {s}\n"
            export_md += "\n"
        
        if step.settings:
            export_md += "### Settings\n"
            for k, v in step.settings.items():
                export_md += f"- {k}: `{v}`\n"
            export_md += "\n"
        
        if step.common_mistakes:
            export_md += "### Common Mistakes\n"
            for m in step.common_mistakes:
                export_md += f"- ❌ {m}\n"
            export_md += "\n"
        
        export_md += "---\n\n"
    
    st.download_button(
        "📄 Download Authority Plan (Markdown)",
        data=export_md,
        file_name=f"{auth_plan.project_id}_authority_plan.md",
        mime="text/markdown"
    )


def render_compliance_tab():
    """Render the Vertex BD Compliance & Acceptance Report tab."""
    if not st.session_state.project:
        st.info("No project analyzed yet. Please upload a file first.")
        return
    
    st.markdown("## Compliance Report")
    st.markdown("Final validation for Vertex BD execution.")
    
    from src.vertex.execution_planner import ExecutionPlanner
    from src.vertex.procedural_authority import ProceduralAuthority
    from src.vertex.compliance_authority import ComplianceAuthority, ComplianceStatus
    from src.pipeline_guard import PipelineDependencyError
    
    project = st.session_state.project
    
    # Generate full pipeline with error handling
    try:
        with st.spinner("Evaluating compliance..."):
            planner = ExecutionPlanner(project)
            execution_plan = planner.generate_plan()
            
            authority = ProceduralAuthority(project, execution_plan)
            auth_plan = authority.generate_authority_plan()
            
            compliance = ComplianceAuthority(project, auth_plan)
            report = compliance.evaluate()
    except PipelineDependencyError as e:
        # Display user-friendly error from pipeline guard
        st.error(f"🔴 **{e.dependency_name}**")
        st.warning(f"📋 **Issue:** {e.failure_reason}")
        st.info(f"💡 **Suggested Action:** {e.user_action}")
        if e.missing_fields:
            st.markdown("**Missing Data:**")
            for field in e.missing_fields:
                st.markdown(f"- {field}")
        return
    
    # SECTION 1: Compliance Summary
    st.markdown("### 📊 Section 1: Compliance Summary")
    
    # Status indicator
    if report.status == ComplianceStatus.APPROVED:
        st.success(f"**Status: ✅ APPROVED** ({report.overall_score}%)")
    elif report.status == ComplianceStatus.CONDITIONAL:
        st.warning(f"**Status: 🟡 CONDITIONAL** ({report.overall_score}%)")
    else:
        st.error(f"**Status: 🔴 BLOCKED** ({report.overall_score}%)")
    
    # Category breakdown
    cols = st.columns(len(report.category_scores))
    for i, cat in enumerate(report.category_scores):
        with cols[i]:
            delta_color = "normal" if cat.score >= 80 else ("off" if cat.score >= 50 else "inverse")
            st.metric(cat.category, f"{cat.score}%", delta=None)
            if cat.issues:
                st.caption(f"⚠️ {len(cat.issues)} issue(s)")
    
    st.markdown("---")
    
    # SECTION 2: Blocking Issues
    st.markdown("### 🔴 Section 2: Blocking Issues")
    if report.blocking_issues:
        st.error(f"**{len(report.blocking_issues)} blocking issue(s) found - MUST be resolved**")
        for issue in report.blocking_issues:
            with st.expander(f"🔴 {issue.category}: {issue.description[:60]}..."):
                st.markdown(f"**Issue:** {issue.description}")
                st.markdown(f"**Vertex Reference:** {issue.vertex_reference}")
                st.markdown(f"**Resolution:** {issue.resolution}")
    else:
        st.success("✅ No blocking issues found")
    
    st.markdown("---")
    
    # SECTION 3: Advisory Notes
    st.markdown("### 🟡 Section 3: Advisory Notes")
    if report.advisory_issues:
        st.warning(f"**{len(report.advisory_issues)} advisory item(s) - review recommended**")
        for issue in report.advisory_issues:
            with st.expander(f"🟡 {issue.category}: {issue.description[:60]}..."):
                st.markdown(f"**Issue:** {issue.description}")
                st.markdown(f"**Vertex Reference:** {issue.vertex_reference}")
                st.markdown(f"**Resolution:** {issue.resolution}")
    else:
        st.success("✅ No advisory issues found")
    
    st.markdown("---")
    
    # SECTION 4: Acceptance Checklist
    st.markdown("### ☑️ Section 4: Acceptance Checklist")
    
    satisfied = sum(1 for item in report.acceptance_checklist if item.is_satisfied)
    total = len(report.acceptance_checklist)
    st.progress(satisfied / total if total > 0 else 0, text=f"{satisfied}/{total} items satisfied")
    
    for item in report.acceptance_checklist:
        icon = "✅" if item.is_satisfied else "☐"
        with st.expander(f"{icon} {item.description}"):
            st.markdown(f"**Vertex Behavior:** {item.vertex_behavior}")
            st.markdown(f"**Reference:** {item.vertex_reference}")
    
    st.markdown("---")
    
    # SECTION 5: Final Authority Statement
    st.markdown("### 🏛️ Section 5: Authority Statement")
    if report.status == ComplianceStatus.APPROVED:
        st.success(report.authority_statement)
    elif report.status == ComplianceStatus.CONDITIONAL:
        st.warning(report.authority_statement)
    else:
        st.error(report.authority_statement)
    
    st.markdown("---")
    
    # SECTION 6: Audit Metadata
    st.markdown("### 🔐 Section 6: Audit Metadata")
    if report.audit:
        audit_cols = st.columns(3)
        with audit_cols[0]:
            st.markdown(f"**Guide Version:** {report.audit.vertex_guide_version}")
            st.markdown(f"**Plan Version:** {report.audit.authority_plan_version}")
        with audit_cols[1]:
            st.markdown(f"**Compliance Score:** {report.audit.compliance_score}%")
            st.markdown(f"**Timestamp:** {report.audit.timestamp}")
        with audit_cols[2]:
            st.markdown(f"**Fingerprint:** `{report.audit.project_fingerprint}`")
            st.markdown(f"**Evaluator:** {report.audit.evaluator}")
    
    # Export
    st.markdown("---")
    st.markdown("### 📥 Export Compliance Report")
    
    # Generate report
    export_md = f"# Vertex BD Compliance Report\n\n"
    export_md += f"**Project:** {report.project_name} ({report.project_id})\n\n"
    export_md += f"**Status:** {report.status.value.upper()}\n\n"
    export_md += f"**Compliance Score:** {report.overall_score}%\n\n"
    export_md += f"---\n\n"
    
    export_md += f"## Category Scores\n\n"
    for cat in report.category_scores:
        export_md += f"- **{cat.category}:** {cat.score}%\n"
    export_md += "\n---\n\n"
    
    if report.blocking_issues:
        export_md += "## 🔴 Blocking Issues\n\n"
        for issue in report.blocking_issues:
            export_md += f"### {issue.category}\n"
            export_md += f"- **Issue:** {issue.description}\n"
            export_md += f"- **Reference:** {issue.vertex_reference}\n"
            export_md += f"- **Resolution:** {issue.resolution}\n\n"
    
    export_md += f"## Authority Statement\n\n{report.authority_statement}\n\n"
    
    if report.audit:
        export_md += f"## Audit Metadata\n\n"
        export_md += f"- Guide Version: {report.audit.vertex_guide_version}\n"
        export_md += f"- Timestamp: {report.audit.timestamp}\n"
        export_md += f"- Fingerprint: {report.audit.project_fingerprint}\n"
    
    st.download_button(
        "📄 Download Compliance Report (Markdown)",
        data=export_md,
        file_name=f"{report.project_id}_compliance_report.md",
        mime="text/markdown"
    )


def render_validation_tab():
    """Render validation results tab."""
    if not st.session_state.project:
        st.info("No project analyzed yet. Please upload a file first.")
        return
    
    project = st.session_state.project
    
    st.markdown("## ⚠️ Validation Results")
    
    if not project.warnings:
        st.success("✅ No validation issues found!")
        return
    
    # Group by severity
    from src.models.cad_models import WarningSeverity
    
    errors = [w for w in project.warnings if w.severity == WarningSeverity.ERROR]
    warnings = [w for w in project.warnings if w.severity == WarningSeverity.WARNING]
    infos = [w for w in project.warnings if w.severity == WarningSeverity.INFO]
    
    # Summary
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Errors", len(errors), delta=None)
    with col2:
        st.metric("Warnings", len(warnings), delta=None)
    with col3:
        st.metric("Info", len(infos), delta=None)
    
    # Errors
    if errors:
        st.markdown("### ❌ Errors")
        for error in errors:
            st.markdown(f"""
            <div class="error-box">
                <strong>{error.category.upper()}</strong>: {error.message}
                {f'<br><em>Element: {error.element_id}</em>' if error.element_id else ''}
                {f'<br>✅ Suggested fix: {error.suggested_fix}' if error.suggested_fix else ''}
            </div>
            """, unsafe_allow_html=True)
    
    # Warnings
    if warnings:
        st.markdown("### ⚠️ Warnings")
        for warning in warnings:
            st.markdown(f"""
            <div class="warning-box">
                <strong>{warning.category.upper()}</strong>: {warning.message}
                {f'<br><em>Element: {warning.element_id}</em>' if warning.element_id else ''}
                {f'<br>✅ Suggested fix: {warning.suggested_fix}' if warning.suggested_fix else ''}
            </div>
            """, unsafe_allow_html=True)
    
    # Info
    if infos:
        st.markdown("### ℹ️ Information")
        for info in infos:
            st.markdown(f"""
            <div class="info-box">
                <strong>{info.category.upper()}</strong>: {info.message}
            </div>
            """, unsafe_allow_html=True)


def main():
    """Main application entry point."""
    initialize_session_state()
    render_header()
    render_sidebar()
    
    # Render current tab
    tab = st.session_state.current_tab
    
    if tab == "upload":
        render_upload_tab()
    elif tab == "results":
        render_results_tab()
    elif tab == "pdf_visual":
        render_pdf_visual_tab()
    elif tab == "execution":
        render_execution_tab()
    elif tab == "authority":
        render_authority_tab()
    elif tab == "compliance":
        render_compliance_tab()
    elif tab == "checklist":
        render_checklist_tab()
    elif tab == "schedules":
        render_schedules_tab()
    elif tab == "guidance":
        render_guidance_tab()
    elif tab == "validation":
        render_validation_tab()


if __name__ == "__main__":
    main()
