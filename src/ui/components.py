"""
Bridge UI Components

Reusable Streamlit components for the Bridge dashboard.
"""

import streamlit as st
from typing import Optional, Any


def render_metric_card(
    label: str,
    value: Any,
    color: str = "#1E88E5",
    icon: str = "",
) -> None:
    """
    Render a styled metric card.
    
    Args:
        label: Metric label
        value: Metric value
        color: Background color
        icon: Optional emoji icon
    """
    st.markdown(f"""
    <div style="
        background: linear-gradient(135deg, {color} 0%, {_darken_color(color)} 100%);
        padding: 1.5rem;
        border-radius: 12px;
        color: white;
        text-align: center;
        box-shadow: 0 4px 12px rgba(0,0,0,0.15);
    ">
        <div style="font-size: 2.5rem; font-weight: 700;">
            {icon} {value}
        </div>
        <div style="font-size: 0.9rem; opacity: 0.9; margin-top: 0.5rem;">
            {label}
        </div>
    </div>
    """, unsafe_allow_html=True)


def render_checklist_item(
    item_id: str,
    step_number: int,
    title: str,
    description: str,
    vertex_path: str,
    status: str,
    inputs: dict,
    notes: list[str],
    common_mistakes: list[str],
    on_complete: Optional[callable] = None,
) -> bool:
    """
    Render a checklist item with expandable details.
    
    Returns:
        True if the item was marked complete
    """
    status_icon = "✅" if status == "completed" else "☐"
    status_class = "completed" if status == "completed" else "pending"
    
    with st.expander(f"{status_icon} Step {step_number}: {title}", expanded=False):
        st.markdown(f"**{description}**")
        
        if vertex_path:
            render_vertex_path(vertex_path)
        
        if inputs:
            st.markdown("**📊 Project Values:**")
            cols = st.columns(min(len(inputs), 3))
            for i, (key, value) in enumerate(inputs.items()):
                with cols[i % len(cols)]:
                    st.info(f"**{key.replace('_', ' ').title()}:** {value}")
        
        if common_mistakes:
            st.markdown("**⚠️ Common Mistakes:**")
            for mistake in common_mistakes:
                render_warning_box(mistake)
        
        if notes:
            st.markdown("**📝 Notes:**")
            for note in notes:
                render_info_box(note)
        
        if status != "completed" and on_complete:
            if st.button(f"✅ Mark Complete", key=f"complete_{item_id}"):
                on_complete(item_id)
                return True
    
    return False


def render_vertex_path(path: str) -> None:
    """Render a Vertex BD navigation path."""
    st.markdown(f"""
    <div style="
        font-family: 'Consolas', 'Monaco', monospace;
        background: linear-gradient(90deg, #F5F5F5 0%, #E8E8E8 100%);
        padding: 0.75rem 1rem;
        border-radius: 6px;
        border-left: 4px solid #1E88E5;
        font-size: 0.9rem;
        margin: 0.5rem 0;
    ">
        📍 <strong>{path}</strong>
    </div>
    """, unsafe_allow_html=True)


def render_warning_box(message: str) -> None:
    """Render a warning box."""
    st.markdown(f"""
    <div style="
        background: #FFF8E1;
        border-left: 4px solid #FFA000;
        padding: 0.75rem 1rem;
        margin: 0.5rem 0;
        border-radius: 4px;
        font-size: 0.9rem;
    ">
        ⚠️ {message}
    </div>
    """, unsafe_allow_html=True)


def render_error_box(message: str) -> None:
    """Render an error box."""
    st.markdown(f"""
    <div style="
        background: #FFEBEE;
        border-left: 4px solid #C62828;
        padding: 0.75rem 1rem;
        margin: 0.5rem 0;
        border-radius: 4px;
        font-size: 0.9rem;
    ">
        ❌ {message}
    </div>
    """, unsafe_allow_html=True)


def render_info_box(message: str) -> None:
    """Render an info box."""
    st.markdown(f"""
    <div style="
        background: #E3F2FD;
        border-left: 4px solid #1976D2;
        padding: 0.75rem 1rem;
        margin: 0.5rem 0;
        border-radius: 4px;
        font-size: 0.9rem;
    ">
        ℹ️ {message}
    </div>
    """, unsafe_allow_html=True)


def render_success_box(message: str) -> None:
    """Render a success box."""
    st.markdown(f"""
    <div style="
        background: #E8F5E9;
        border-left: 4px solid #2E7D32;
        padding: 0.75rem 1rem;
        margin: 0.5rem 0;
        border-radius: 4px;
        font-size: 0.9rem;
    ">
        ✅ {message}
    </div>
    """, unsafe_allow_html=True)


def render_schedule_table(
    name: str,
    columns: list[str],
    data: list[dict],
    show_download: bool = True,
) -> None:
    """
    Render a schedule table with optional download.
    
    Args:
        name: Schedule name
        columns: Column names
        data: List of row dictionaries
        show_download: Whether to show download button
    """
    st.markdown(f"### 📋 {name}")
    
    if not data:
        st.info("No data available")
        return
    
    # Display table
    st.dataframe(data, use_container_width=True)
    
    # Download button
    if show_download:
        csv_content = _data_to_csv(columns, data)
        st.download_button(
            f"📥 Download {name} CSV",
            data=csv_content,
            file_name=f"{name.lower().replace(' ', '_')}.csv",
            mime="text/csv",
        )


def render_guidance_step(
    step_number: int,
    title: str,
    reason: str,
    vertex_module: str,
    vertex_path: str,
    settings: dict,
    project_values: dict,
    substeps: list[str],
    common_mistakes: list[str],
) -> None:
    """Render a complete guidance step."""
    st.markdown(f"### Step {step_number}: {title}")
    
    # Why this step
    st.markdown("#### 💡 Why This Step")
    render_info_box(reason)
    
    # Vertex navigation
    st.markdown("#### 📍 Vertex BD Navigation")
    render_vertex_path(f"{vertex_module} >> {vertex_path}")
    
    # Project values
    if project_values:
        st.markdown("#### 📊 Project Values")
        cols = st.columns(min(len(project_values), 4))
        for i, (key, value) in enumerate(project_values.items()):
            with cols[i % len(cols)]:
                st.metric(key.replace("_", " ").title(), value)
    
    # Settings
    if settings:
        st.markdown("#### ⚙️ Settings")
        for key, value in settings.items():
            st.markdown(f"- **{key}:** {value}")
    
    # Substeps
    if substeps:
        st.markdown("#### 📝 Detailed Steps")
        for i, substep in enumerate(substeps, 1):
            st.markdown(f"{i}. {substep}")
    
    # Common mistakes
    if common_mistakes:
        st.markdown("#### ⚠️ Common Mistakes to Avoid")
        for mistake in common_mistakes:
            render_warning_box(mistake)


def render_project_summary(
    project_id: str,
    project_name: str,
    external_walls: int,
    internal_lb_walls: int,
    internal_nlb_walls: int,
    doors: int,
    windows: int,
    warnings_count: int,
) -> None:
    """Render project summary dashboard."""
    st.markdown(f"### 📊 Project Summary")
    st.markdown(f"**Project:** {project_name} (`{project_id}`)")
    
    # Metrics row
    col1, col2, col3, col4, col5, col6 = st.columns(6)
    
    with col1:
        st.metric("External", external_walls)
    with col2:
        st.metric("Internal LB", internal_lb_walls)
    with col3:
        st.metric("Internal NLB", internal_nlb_walls)
    with col4:
        st.metric("Doors", doors)
    with col5:
        st.metric("Windows", windows)
    with col6:
        delta_color = "inverse" if warnings_count > 0 else "off"
        st.metric("Warnings", warnings_count)


def render_validation_panel(warnings: list[dict]) -> None:
    """
    Render validation warnings panel.
    
    Args:
        warnings: List of warning dictionaries with severity, category, message, etc.
    """
    if not warnings:
        render_success_box("No validation issues found!")
        return
    
    # Group by severity
    errors = [w for w in warnings if w.get("severity") == "error"]
    warns = [w for w in warnings if w.get("severity") == "warning"]
    infos = [w for w in warnings if w.get("severity") == "info"]
    
    # Summary
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Errors", len(errors))
    with col2:
        st.metric("Warnings", len(warns))
    with col3:
        st.metric("Info", len(infos))
    
    # Errors
    if errors:
        st.markdown("### ❌ Errors")
        for error in errors:
            render_error_box(
                f"**{error.get('category', '').upper()}**: {error.get('message', '')}"
                + (f" (Element: {error.get('element_id')})" if error.get('element_id') else "")
            )
    
    # Warnings
    if warns:
        st.markdown("### ⚠️ Warnings")
        for warning in warns:
            render_warning_box(
                f"**{warning.get('category', '').upper()}**: {warning.get('message', '')}"
            )
    
    # Info
    if infos:
        st.markdown("### ℹ️ Information")
        for info in infos:
            render_info_box(
                f"**{info.get('category', '').upper()}**: {info.get('message', '')}"
            )


def render_progress_bar(current: int, total: int, label: str = "Progress") -> None:
    """Render a styled progress bar."""
    percent = (current / total * 100) if total > 0 else 0
    
    st.markdown(f"**{label}:** {percent:.0f}% ({current}/{total})")
    st.progress(percent / 100)


# =============================================================================
# Helper Functions
# =============================================================================

def _darken_color(hex_color: str, factor: float = 0.8) -> str:
    """Darken a hex color."""
    hex_color = hex_color.lstrip('#')
    rgb = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
    darkened = tuple(int(c * factor) for c in rgb)
    return f"#{darkened[0]:02x}{darkened[1]:02x}{darkened[2]:02x}"


def _data_to_csv(columns: list[str], data: list[dict]) -> str:
    """Convert data to CSV string."""
    lines = [",".join(columns)]
    for row in data:
        values = [str(row.get(col, "")) for col in columns]
        lines.append(",".join(values))
    return "\n".join(lines)
