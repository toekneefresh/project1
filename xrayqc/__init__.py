"""
XrayQC - Crystal-to-Structure Quality Dashboard

A tool for parsing crystallography outputs and generating
interactive quality reports for APS beamline researchers.
"""

__version__ = "1.0.0"
__author__ = "APS Research Team"

from .metrics import DataQualityMetrics, ModelQualityMetrics
from .report import ReportGenerator

__all__ = [
    "DataQualityMetrics",
    "ModelQualityMetrics", 
    "ReportGenerator",
]
