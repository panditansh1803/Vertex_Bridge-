# Bridge: CAD Analysis & Vertex BD Intelligence System

An industry-grade engineering intelligence system for analyzing CAD files (.dwg, .dxf) and guiding steel detailers through Vertex BD workflows.

## Features

- **CAD Parsing**: Extract walls, doors, windows, structural elements from DWG/DXF files
- **Geometry Reasoning**: Classify walls, detect openings, infer heights and thicknesses
- **Construction Logic**: Validate spans, detect conflicts, enforce engineering rules
- **Vertex BD Intelligence**: Generate project-specific checklists and step-by-step guidance
- **Schedules & Tables**: Query any element without reopening CAD files

## Installation

```bash
cd Bridge
pip install -r requirements.txt
```

## Usage

### Start the API Server
```bash
uvicorn src.main:app --reload
```

### Start the Streamlit UI
```bash
streamlit run src/ui/app.py
```

## Project Structure

```
Bridge/
├── src/
│   ├── main.py              # FastAPI entry point
│   ├── config.py            # Configuration
│   ├── parsers/             # CAD parsing modules
│   ├── reasoning/           # Geometry reasoning engine
│   ├── construction/        # Construction logic
│   ├── vertex/              # Vertex BD intelligence
│   ├── models/              # Data models
│   └── ui/                  # Streamlit UI
├── data/                    # Vertex rules and sample files
├── tests/                   # Test suite
└── Vertex_Master_Guide.txt  # Source detailing manual
```

## Workflow

1. **File Ingestion** - Upload CAD files
2. **Deep Analysis** - Parse and classify all elements
3. **Construction Reasoning** - Infer intent and detect conflicts
4. **Vertex Guidance** - Generate step-by-step instructions
5. **Schedules** - Query any element data

## License

Proprietary - Steelcraft Framing
