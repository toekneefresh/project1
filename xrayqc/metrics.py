"""
Quality Metrics Module

Provides data quality and model quality metric calculations, 
thresholds, and Go/No-Go recommendations.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from enum import Enum


class QualityLevel(Enum):
    """Quality assessment levels."""
    EXCELLENT = "excellent"
    GOOD = "good"
    ACCEPTABLE = "acceptable"
    MARGINAL = "marginal"
    POOR = "poor"


class RecommendationType(Enum):
    """Types of recommendations."""
    GO = "go"
    CAUTION = "caution"
    NO_GO = "no_go"


@dataclass
class Recommendation:
    """A single Go/No-Go recommendation."""
    type: RecommendationType
    category: str
    message: str
    metric_name: str
    metric_value: float
    threshold: float
    severity: int = 1  # 1-5, 5 being most severe


@dataclass
class DataQualityMetrics:
    """Data quality metrics from processing."""
    resolution_high: float = 0.0
    resolution_low: float = 0.0
    completeness: float = 0.0
    redundancy: float = 0.0
    i_sigma: float = 0.0
    i_sigma_outer: float = 0.0
    cc_half: float = 0.0
    cc_half_outer: float = 0.0
    r_merge: float = 0.0
    r_meas: float = 0.0
    r_pim: float = 0.0
    
    def assess_quality(self) -> QualityLevel:
        """Assess overall data quality."""
        scores = []
        
        # Completeness scoring
        if self.completeness >= 98:
            scores.append(5)
        elif self.completeness >= 95:
            scores.append(4)
        elif self.completeness >= 90:
            scores.append(3)
        elif self.completeness >= 80:
            scores.append(2)
        else:
            scores.append(1)
        
        # CC1/2 scoring
        if self.cc_half >= 0.99:
            scores.append(5)
        elif self.cc_half >= 0.95:
            scores.append(4)
        elif self.cc_half >= 0.90:
            scores.append(3)
        elif self.cc_half >= 0.80:
            scores.append(2)
        else:
            scores.append(1)
        
        # I/sigma scoring
        if self.i_sigma >= 20:
            scores.append(5)
        elif self.i_sigma >= 10:
            scores.append(4)
        elif self.i_sigma >= 5:
            scores.append(3)
        elif self.i_sigma >= 2:
            scores.append(2)
        else:
            scores.append(1)
        
        avg_score = sum(scores) / len(scores)
        
        if avg_score >= 4.5:
            return QualityLevel.EXCELLENT
        elif avg_score >= 3.5:
            return QualityLevel.GOOD
        elif avg_score >= 2.5:
            return QualityLevel.ACCEPTABLE
        elif avg_score >= 1.5:
            return QualityLevel.MARGINAL
        else:
            return QualityLevel.POOR


@dataclass
class ModelQualityMetrics:
    """Model quality metrics from refinement."""
    r_work: float = 0.0
    r_free: float = 0.0
    r_gap: float = 0.0
    resolution: float = 0.0
    ramachandran_favored: float = 0.0
    ramachandran_outliers: float = 0.0
    rotamer_outliers: float = 0.0
    clashscore: float = 0.0
    molprobity_score: float = 0.0
    bond_rmsd: float = 0.0
    angle_rmsd: float = 0.0
    average_b_factor: float = 0.0
    
    def assess_quality(self) -> QualityLevel:
        """Assess overall model quality."""
        scores = []
        
        # R-free scoring (based on resolution)
        expected_rfree = 0.10 + 0.05 * self.resolution  # Rough expectation
        if self.r_free <= expected_rfree:
            scores.append(5)
        elif self.r_free <= expected_rfree + 0.03:
            scores.append(4)
        elif self.r_free <= expected_rfree + 0.06:
            scores.append(3)
        elif self.r_free <= expected_rfree + 0.10:
            scores.append(2)
        else:
            scores.append(1)
        
        # Ramachandran scoring
        if self.ramachandran_favored >= 98:
            scores.append(5)
        elif self.ramachandran_favored >= 95:
            scores.append(4)
        elif self.ramachandran_favored >= 90:
            scores.append(3)
        elif self.ramachandran_favored >= 85:
            scores.append(2)
        else:
            scores.append(1)
        
        # Clashscore scoring
        if self.clashscore <= 2:
            scores.append(5)
        elif self.clashscore <= 5:
            scores.append(4)
        elif self.clashscore <= 10:
            scores.append(3)
        elif self.clashscore <= 20:
            scores.append(2)
        else:
            scores.append(1)
        
        avg_score = sum(scores) / len(scores) if scores else 3
        
        if avg_score >= 4.5:
            return QualityLevel.EXCELLENT
        elif avg_score >= 3.5:
            return QualityLevel.GOOD
        elif avg_score >= 2.5:
            return QualityLevel.ACCEPTABLE
        elif avg_score >= 1.5:
            return QualityLevel.MARGINAL
        else:
            return QualityLevel.POOR


class GoNoGoAnalyzer:
    """Analyzes metrics and provides Go/No-Go recommendations."""
    
    # Thresholds for recommendations
    THRESHOLDS = {
        # Data quality thresholds
        "cc_half_outer_min": 0.30,
        "i_sigma_outer_min": 1.0,
        "completeness_min": 90.0,
        "redundancy_min": 3.0,
        
        # Model quality thresholds
        "r_gap_max": 0.05,
        "ramachandran_outliers_max": 0.5,
        "clashscore_max": 10.0,
        "rotamer_outliers_max": 2.0,
    }
    
    def __init__(self):
        self.recommendations: List[Recommendation] = []
    
    def analyze(
        self, 
        data_metrics: Optional[DataQualityMetrics] = None,
        model_metrics: Optional[ModelQualityMetrics] = None
    ) -> List[Recommendation]:
        """Analyze metrics and generate recommendations."""
        self.recommendations = []
        
        if data_metrics:
            self._analyze_data_quality(data_metrics)
        
        if model_metrics:
            self._analyze_model_quality(model_metrics)
        
        # Sort by severity (highest first)
        self.recommendations.sort(key=lambda r: r.severity, reverse=True)
        
        return self.recommendations
    
    def _analyze_data_quality(self, metrics: DataQualityMetrics) -> None:
        """Analyze data quality metrics."""
        
        # CC1/2 in outer shell
        if metrics.cc_half_outer < self.THRESHOLDS["cc_half_outer_min"]:
            self.recommendations.append(Recommendation(
                type=RecommendationType.CAUTION,
                category="Data Quality",
                message=f"CC1/2 drops to {metrics.cc_half_outer:.2f} in outer shell. "
                        f"Consider truncating resolution to improve data quality.",
                metric_name="CC1/2 (outer shell)",
                metric_value=metrics.cc_half_outer,
                threshold=self.THRESHOLDS["cc_half_outer_min"],
                severity=4,
            ))
        
        # I/sigma in outer shell
        if metrics.i_sigma_outer < self.THRESHOLDS["i_sigma_outer_min"]:
            self.recommendations.append(Recommendation(
                type=RecommendationType.CAUTION,
                category="Data Quality",
                message=f"I/σ(I) is {metrics.i_sigma_outer:.1f} in outer shell. "
                        f"Weak outer shell data may affect refinement.",
                metric_name="I/σ(I) (outer shell)",
                metric_value=metrics.i_sigma_outer,
                threshold=self.THRESHOLDS["i_sigma_outer_min"],
                severity=3,
            ))
        
        # Completeness
        if metrics.completeness < self.THRESHOLDS["completeness_min"]:
            self.recommendations.append(Recommendation(
                type=RecommendationType.CAUTION,
                category="Data Quality",
                message=f"Completeness is {metrics.completeness:.1f}%. "
                        f"Incomplete data may cause bias in maps.",
                metric_name="Completeness",
                metric_value=metrics.completeness,
                threshold=self.THRESHOLDS["completeness_min"],
                severity=3,
            ))
        
        # Redundancy
        if metrics.redundancy < self.THRESHOLDS["redundancy_min"]:
            self.recommendations.append(Recommendation(
                type=RecommendationType.CAUTION,
                category="Data Quality",
                message=f"Redundancy is {metrics.redundancy:.1f}. "
                        f"Low redundancy affects error estimation.",
                metric_name="Redundancy",
                metric_value=metrics.redundancy,
                threshold=self.THRESHOLDS["redundancy_min"],
                severity=2,
            ))
        
        # Good data indicators
        if metrics.cc_half >= 0.99 and metrics.completeness >= 98:
            self.recommendations.append(Recommendation(
                type=RecommendationType.GO,
                category="Data Quality",
                message="Excellent data quality! High CC1/2 and completeness.",
                metric_name="Overall Data Quality",
                metric_value=metrics.cc_half,
                threshold=0.99,
                severity=0,
            ))
    
    def _analyze_model_quality(self, metrics: ModelQualityMetrics) -> None:
        """Analyze model quality metrics."""
        
        # R-factor gap (potential model bias)
        if metrics.r_gap > self.THRESHOLDS["r_gap_max"]:
            self.recommendations.append(Recommendation(
                type=RecommendationType.CAUTION,
                category="Model Quality",
                message=f"Rfree-Rwork gap is {metrics.r_gap*100:.1f}%. "
                        f"High gap may indicate model bias or overfitting.",
                metric_name="R-factor gap",
                metric_value=metrics.r_gap,
                threshold=self.THRESHOLDS["r_gap_max"],
                severity=4,
            ))
        
        # Ramachandran outliers
        if metrics.ramachandran_outliers > self.THRESHOLDS["ramachandran_outliers_max"]:
            self.recommendations.append(Recommendation(
                type=RecommendationType.CAUTION,
                category="Geometry",
                message=f"Ramachandran outliers: {metrics.ramachandran_outliers:.1f}%. "
                        f"Check backbone geometry.",
                metric_name="Ramachandran outliers",
                metric_value=metrics.ramachandran_outliers,
                threshold=self.THRESHOLDS["ramachandran_outliers_max"],
                severity=3,
            ))
        
        # Clashscore
        if metrics.clashscore > self.THRESHOLDS["clashscore_max"]:
            self.recommendations.append(Recommendation(
                type=RecommendationType.CAUTION,
                category="Geometry",
                message=f"Clashscore is {metrics.clashscore:.1f}. "
                        f"Consider running geometry minimization.",
                metric_name="Clashscore",
                metric_value=metrics.clashscore,
                threshold=self.THRESHOLDS["clashscore_max"],
                severity=3,
            ))
        
        # Rotamer outliers
        if metrics.rotamer_outliers > self.THRESHOLDS["rotamer_outliers_max"]:
            self.recommendations.append(Recommendation(
                type=RecommendationType.CAUTION,
                category="Geometry",
                message=f"Rotamer outliers: {metrics.rotamer_outliers:.1f}%. "
                        f"Review sidechain conformations.",
                metric_name="Rotamer outliers",
                metric_value=metrics.rotamer_outliers,
                threshold=self.THRESHOLDS["rotamer_outliers_max"],
                severity=2,
            ))
        
        # Good model indicators
        if (metrics.ramachandran_favored >= 97 and 
            metrics.clashscore <= 3 and 
            metrics.r_gap <= 0.04):
            self.recommendations.append(Recommendation(
                type=RecommendationType.GO,
                category="Model Quality",
                message="Excellent model quality! Good geometry and R-factors.",
                metric_name="Overall Model Quality",
                metric_value=metrics.ramachandran_favored,
                threshold=97,
                severity=0,
            ))
    
    def get_overall_verdict(self) -> RecommendationType:
        """Get overall Go/No-Go verdict."""
        if not self.recommendations:
            return RecommendationType.GO
        
        # Check for any NO_GO
        if any(r.type == RecommendationType.NO_GO for r in self.recommendations):
            return RecommendationType.NO_GO
        
        # Check for severe cautions (severity >= 4)
        severe_cautions = [r for r in self.recommendations 
                          if r.type == RecommendationType.CAUTION and r.severity >= 4]
        
        if len(severe_cautions) >= 2:
            return RecommendationType.NO_GO
        elif severe_cautions:
            return RecommendationType.CAUTION
        
        # Check for multiple moderate cautions
        moderate_cautions = [r for r in self.recommendations 
                            if r.type == RecommendationType.CAUTION and r.severity >= 3]
        
        if len(moderate_cautions) >= 3:
            return RecommendationType.CAUTION
        
        return RecommendationType.GO
    
    def to_dict(self) -> Dict[str, Any]:
        """Export recommendations as dictionary."""
        return {
            "overall_verdict": self.get_overall_verdict().value,
            "recommendations": [
                {
                    "type": r.type.value,
                    "category": r.category,
                    "message": r.message,
                    "metric_name": r.metric_name,
                    "metric_value": r.metric_value,
                    "threshold": r.threshold,
                    "severity": r.severity,
                }
                for r in self.recommendations
            ]
        }
