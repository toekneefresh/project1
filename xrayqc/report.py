"""
Report Generator Module

Generates HTML reports and JSON exports from parsed crystallography data.
"""

import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .metrics import (
    DataQualityMetrics, 
    ModelQualityMetrics, 
    GoNoGoAnalyzer,
    QualityLevel,
)


class ReportGenerator:
    """Generate HTML reports and JSON exports."""
    
    def __init__(self, template_dir: Optional[str] = None):
        """Initialize the report generator."""
        if template_dir is None:
            template_dir = Path(__file__).parent / "templates"
        
        self.env = Environment(
            loader=FileSystemLoader(str(template_dir)),
            autoescape=select_autoescape(['html', 'xml']),
        )
        
        self.data_quality: Optional[DataQualityMetrics] = None
        self.model_quality: Optional[ModelQualityMetrics] = None
        self.resolution_shells: List[Dict] = []
        self.refinement_cycles: List[Dict] = []
        self.analyzer = GoNoGoAnalyzer()
        
        # Crystal parameters
        self.space_group = ""
        self.unit_cell = ""
        self.wavelength = 0.0
        self.dataset_name = "Unknown Dataset"
    
    def load_data(
        self,
        data_metrics: Optional[DataQualityMetrics] = None,
        model_metrics: Optional[ModelQualityMetrics] = None,
        resolution_shells: Optional[List[Dict]] = None,
        refinement_cycles: Optional[List[Dict]] = None,
        space_group: str = "",
        unit_cell: str = "",
        wavelength: float = 0.0,
        dataset_name: str = "Dataset",
    ) -> None:
        """Load metrics data for report generation."""
        self.data_quality = data_metrics or DataQualityMetrics()
        self.model_quality = model_metrics or ModelQualityMetrics()
        self.resolution_shells = resolution_shells or []
        self.refinement_cycles = refinement_cycles or []
        self.space_group = space_group
        self.unit_cell = unit_cell
        self.wavelength = wavelength
        self.dataset_name = dataset_name
        
        # Analyze metrics
        self.analyzer.analyze(data_metrics, model_metrics)
    
    def generate_html_report(self, output_path: str) -> str:
        """Generate an HTML report and save to file."""
        template = self.env.get_template("report.html")
        
        # Determine quality levels and scores
        data_quality_level = self.data_quality.assess_quality() if self.data_quality else QualityLevel.ACCEPTABLE
        model_quality_level = self.model_quality.assess_quality() if self.model_quality else QualityLevel.ACCEPTABLE
        
        quality_scores = {
            QualityLevel.EXCELLENT: 100,
            QualityLevel.GOOD: 80,
            QualityLevel.ACCEPTABLE: 60,
            QualityLevel.MARGINAL: 40,
            QualityLevel.POOR: 20,
        }
        
        # Prepare recommendations
        recommendations = [
            {
                "type": r.type.value,
                "category": r.category,
                "message": r.message,
            }
            for r in self.analyzer.recommendations
        ]
        
        # Render template
        html_content = template.render(
            dataset_name=self.dataset_name,
            generation_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            verdict=self.analyzer.get_overall_verdict().value,
            
            # Data quality
            data_quality=self.data_quality,
            data_quality_level=data_quality_level.value,
            data_quality_score=quality_scores[data_quality_level],
            
            # Model quality
            model_quality=self.model_quality,
            model_quality_level=model_quality_level.value,
            model_quality_score=quality_scores[model_quality_level],
            
            # Crystal parameters
            space_group=self.space_group or "P1",
            unit_cell=self.unit_cell or "Unknown",
            wavelength=self.wavelength,
            
            # Recommendations
            recommendations=recommendations,
            
            # Shell data for table and charts
            resolution_shells=self.resolution_shells,
            resolution_shells_json=json.dumps(self.resolution_shells),
            refinement_cycles_json=json.dumps(self.refinement_cycles),
        )
        
        # Write to file
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(html_content)
        
        return str(output)
    
    def export_json(self, output_path: str) -> str:
        """Export data as FAIR-compliant JSON."""
        export_data = {
            "metadata": {
                "dataset_name": self.dataset_name,
                "generation_time": datetime.now().isoformat(),
                "tool_version": "1.0.0",
                "schema_version": "1.0",
            },
            "crystal_parameters": {
                "space_group": self.space_group,
                "unit_cell": self.unit_cell,
                "wavelength": self.wavelength,
            },
            "data_quality": {
                "resolution_high": self.data_quality.resolution_high if self.data_quality else 0,
                "resolution_low": self.data_quality.resolution_low if self.data_quality else 0,
                "completeness": self.data_quality.completeness if self.data_quality else 0,
                "redundancy": self.data_quality.redundancy if self.data_quality else 0,
                "i_sigma": self.data_quality.i_sigma if self.data_quality else 0,
                "i_sigma_outer_shell": self.data_quality.i_sigma_outer if self.data_quality else 0,
                "cc_half": self.data_quality.cc_half if self.data_quality else 0,
                "cc_half_outer_shell": self.data_quality.cc_half_outer if self.data_quality else 0,
                "r_merge": self.data_quality.r_merge if self.data_quality else 0,
                "r_meas": self.data_quality.r_meas if self.data_quality else 0,
            },
            "model_quality": {
                "r_work": self.model_quality.r_work if self.model_quality else 0,
                "r_free": self.model_quality.r_free if self.model_quality else 0,
                "r_gap": self.model_quality.r_gap if self.model_quality else 0,
                "resolution": self.model_quality.resolution if self.model_quality else 0,
                "ramachandran_favored": self.model_quality.ramachandran_favored if self.model_quality else 0,
                "ramachandran_outliers": self.model_quality.ramachandran_outliers if self.model_quality else 0,
                "rotamer_outliers": self.model_quality.rotamer_outliers if self.model_quality else 0,
                "clashscore": self.model_quality.clashscore if self.model_quality else 0,
                "molprobity_score": self.model_quality.molprobity_score if self.model_quality else 0,
                "average_b_factor": self.model_quality.average_b_factor if self.model_quality else 0,
            },
            "resolution_shells": self.resolution_shells,
            "refinement_history": self.refinement_cycles,
            "recommendations": self.analyzer.to_dict(),
        }
        
        # Write to file
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(export_data, indent=2))
        
        return str(output)


def generate_demo_report(output_dir: str) -> tuple:
    """Generate a demo report with sample data."""
    from .parsers import XDSParser, PhenixParser
    
    # Create sample metrics
    data_metrics = DataQualityMetrics(
        resolution_high=1.85,
        resolution_low=50.0,
        completeness=98.5,
        redundancy=8.2,
        i_sigma=18.5,
        i_sigma_outer=2.8,
        cc_half=0.985,
        cc_half_outer=0.65,
        r_merge=0.068,
        r_meas=0.075,
    )
    
    model_metrics = ModelQualityMetrics(
        r_work=0.178,
        r_free=0.215,
        r_gap=0.037,
        resolution=1.85,
        ramachandran_favored=97.2,
        ramachandran_outliers=0.3,
        rotamer_outliers=1.2,
        clashscore=3.5,
        molprobity_score=1.45,
        average_b_factor=28.5,
    )
    
    # Demo resolution shells
    resolution_shells = [
        {"resolution_low": 50.0, "resolution_high": 3.5, "completeness": 99.8, "redundancy": 12.5, "i_sigma": 45.2, "cc_half": 0.998, "r_merge": 0.045, "r_meas": 0.048},
        {"resolution_low": 3.5, "resolution_high": 2.8, "completeness": 99.5, "redundancy": 11.8, "i_sigma": 32.1, "cc_half": 0.995, "r_merge": 0.052, "r_meas": 0.056},
        {"resolution_low": 2.8, "resolution_high": 2.4, "completeness": 98.9, "redundancy": 10.2, "i_sigma": 21.5, "cc_half": 0.988, "r_merge": 0.068, "r_meas": 0.073},
        {"resolution_low": 2.4, "resolution_high": 2.1, "completeness": 97.2, "redundancy": 8.5, "i_sigma": 12.8, "cc_half": 0.965, "r_merge": 0.095, "r_meas": 0.103},
        {"resolution_low": 2.1, "resolution_high": 1.95, "completeness": 94.5, "redundancy": 6.8, "i_sigma": 6.5, "cc_half": 0.912, "r_merge": 0.145, "r_meas": 0.158},
        {"resolution_low": 1.95, "resolution_high": 1.85, "completeness": 88.2, "redundancy": 5.2, "i_sigma": 2.8, "cc_half": 0.65, "r_merge": 0.245, "r_meas": 0.268},
    ]
    
    # Demo refinement cycles
    refinement_cycles = [
        {"cycle": 1, "r_work": 0.285, "r_free": 0.312},
        {"cycle": 2, "r_work": 0.258, "r_free": 0.285},
        {"cycle": 3, "r_work": 0.235, "r_free": 0.262},
        {"cycle": 4, "r_work": 0.218, "r_free": 0.245},
        {"cycle": 5, "r_work": 0.205, "r_free": 0.235},
        {"cycle": 6, "r_work": 0.195, "r_free": 0.228},
        {"cycle": 7, "r_work": 0.188, "r_free": 0.222},
        {"cycle": 8, "r_work": 0.182, "r_free": 0.218},
        {"cycle": 9, "r_work": 0.180, "r_free": 0.216},
        {"cycle": 10, "r_work": 0.178, "r_free": 0.215},
    ]
    
    # Generate report
    generator = ReportGenerator()
    generator.load_data(
        data_metrics=data_metrics,
        model_metrics=model_metrics,
        resolution_shells=resolution_shells,
        refinement_cycles=refinement_cycles,
        space_group="P 21 21 21",
        unit_cell="45.2 67.8 89.4 90.0 90.0 90.0",
        wavelength=0.9792,
        dataset_name="Demo Crystal Dataset",
    )
    
    output_path = Path(output_dir)
    html_path = generator.generate_html_report(output_path / "demo_report.html")
    json_path = generator.export_json(output_path / "demo_report.json")
    
    return html_path, json_path
