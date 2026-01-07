# XrayQC - Crystal-to-Structure Quality Dashboard

A powerful CLI tool that analyzes X-ray crystallography processing and refinement outputs to generate interactive quality reports with **Go/No-Go recommendations** for APS beamline researchers.

![Python](https://img.shields.io/badge/python-3.8+-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)

## Features

- 📊 **Parse multiple formats**: XDS/XSCALE, AIMLESS/CCP4, PHENIX/REFMAC
- 📈 **Interactive charts**: Resolution vs CC₁/₂, R-factor progression
- ✅ **Go/No-Go recommendations**: Automated quality assessment with actionable advice
- 📋 **Resolution shell tables**: Complete per-shell statistics
- 🗃️ **FAIR JSON export**: Structured data for database ingestion
- 🎨 **Beautiful dark theme**: Modern, responsive HTML reports

## Installation

```bash
# Clone the repository
cd Project_1

# Install dependencies
pip install -r requirements.txt

# Install as CLI tool
pip install -e .
```

## Quick Start

```bash
# Generate a demo report
xrayqc --demo --out reports/

# Process a dataset directory
xrayqc --input /path/to/dataset/ --out reports/

# Include JSON export
xrayqc --input /path/to/dataset/ --out reports/ --json
```

## Usage

```
Usage: xrayqc [OPTIONS]

Options:
  -i, --input PATH    Input directory with crystallography files
  -o, --out PATH      Output directory for reports (default: ./reports)
  --json              Also export FAIR-compliant JSON data
  --demo              Generate a demo report with sample data
  -n, --name TEXT     Custom dataset name
  --strict            Fail if no valid crystallography files found (exit 3)
  -v, --verbose       Enable verbose logging
  -q, --quiet         Suppress all output except errors
  --version           Show version
  --help              Show this message
```

## Supported Input Files

| Software | File Types |
|----------|------------|
| XDS | `CORRECT.LP`, `XSCALE.LP`, `XDS_ASCII.HKL` |
| AIMLESS | `*_aimless.log`, `*.log` |
| PHENIX | `*phenix*.log`, `*refine*.log` |
| REFMAC | `*refmac*.log` |

## Go/No-Go Heuristics

The tool applies these decision rules:

| Condition | Recommendation |
|-----------|----------------|
| CC₁/₂ < 0.3 in outer shell | Suggest resolution truncation |
| R<sub>free</sub> - R<sub>work</sub> > 5% | Flag potential model bias |
| Completeness < 90% | Warn about incomplete data |
| I/σ(I) < 1.0 in outer shell | Suggest removing weak data |
| Clashscore > 10 | Recommend geometry cleanup |

## Example Report

The generated report includes:

1. **Quality Overview**: Key metrics with color-coded indicators
2. **Interactive Charts**: Plotly-powered visualizations
3. **Go/No-Go Box**: Actionable recommendations
4. **Resolution Table**: Complete shell statistics
5. **JSON Export**: FAIR-compliant structured data

## Project Structure

```
Project_1/
├── xrayqc/
│   ├── __init__.py
│   ├── cli.py              # Command-line interface
│   ├── metrics.py          # Quality metrics & Go/No-Go logic
│   ├── report.py           # HTML & JSON generation
│   ├── parsers/
│   │   ├── xds_parser.py   # XDS/XSCALE parser
│   │   ├── aimless_parser.py
│   │   └── phenix_parser.py
│   └── templates/
│       └── report.html     # Jinja2 report template
├── demo_data/              # Sample files for testing
├── requirements.txt
└── pyproject.toml
```

## How This Helps APS Users

- **Saves time**: Automated quality assessment instead of manual log reading
- **Consistent decisions**: Standardized thresholds across all datasets
- **Documentation**: HTML reports for lab notebooks and publications
- **Database-ready**: JSON export for LIMS integration

## License

MIT License - see LICENSE for details
