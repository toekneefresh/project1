"""
XrayQC Command-Line Interface

Usage:
    xrayqc --input folder/ --out reports/
    xrayqc --input folder/ --out reports/ --json
    xrayqc --demo --out reports/
"""

import re
import sys
import logging
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional, List, Tuple

import click

from .parsers import XDSParser, AimlessParser, PhenixParser
from .metrics import DataQualityMetrics, ModelQualityMetrics, GoNoGoAnalyzer, RecommendationType
from .report import ReportGenerator, generate_demo_report


# Configure logging
log = logging.getLogger("xrayqc")


@dataclass
class DiscoveredFiles:
    """Typed container for discovered crystallography files."""
    xds: List[Path] = field(default_factory=list)
    aimless: List[Path] = field(default_factory=list)
    phenix: List[Path] = field(default_factory=list)
    
    def is_empty(self) -> bool:
        return not (self.xds or self.aimless or self.phenix)
    
    def summary(self) -> str:
        parts = []
        if self.xds:
            parts.append(f"{len(self.xds)} XDS")
        if self.aimless:
            parts.append(f"{len(self.aimless)} AIMLESS")
        if self.phenix:
            parts.append(f"{len(self.phenix)} PHENIX")
        return ", ".join(parts) if parts else "none"


@dataclass
class ProcessResult:
    """Result of processing a dataset."""
    html_path: Optional[str] = None
    json_path: Optional[str] = None
    verdict: RecommendationType = RecommendationType.GO
    recommendations: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    dataset_name: str = ""


def safe_slug(s: str) -> str:
    """Sanitize string for safe file naming."""
    return re.sub(r"[^A-Za-z0-9._-]+", "_", s).strip("_")


def safe_head_text(path: Path, n: int = 2000) -> str:
    """Safely read first n bytes of a file for sniffing."""
    try:
        if path.stat().st_size > 5_000_000:  # Skip files > 5 MB
            return ""
        return path.read_text(errors="ignore")[:n]
    except Exception:
        return ""


def find_files(input_dir: Path) -> DiscoveredFiles:
    """Find crystallography output files in directory."""
    files = DiscoveredFiles()
    
    for path in input_dir.rglob('*'):
        if not path.is_file():
            continue
            
        name = path.name.upper()
        
        # XDS files - known filenames only
        if name in ('CORRECT.LP', 'XSCALE.LP', 'XDS_ASCII.HKL'):
            files.xds.append(path)
            log.debug(f"Found XDS file: {path}")
        elif name.endswith('.LP') and 'XDS' in name:
            files.xds.append(path)
            log.debug(f"Found XDS file: {path}")
        
        # AIMLESS files - specific patterns
        elif 'AIMLESS' in name and name.endswith('.LOG'):
            files.aimless.append(path)
            log.debug(f"Found AIMLESS file: {path}")
        elif name.endswith('.LOG') and 'SCALA' in name:
            files.aimless.append(path)
            log.debug(f"Found AIMLESS file: {path}")
        
        # PHENIX/REFMAC files - specific patterns (no content sniffing of random files)
        elif name.endswith('.LOG') and any(k in name for k in ('PHENIX', 'REFINE', 'REFMAC')):
            files.phenix.append(path)
            log.debug(f"Found PHENIX/REFMAC file: {path}")
    
    return files


def to_data_quality_metrics(parsed_data, shells) -> Tuple[DataQualityMetrics, List[dict]]:
    """Convert parsed data to DataQualityMetrics and shell list."""
    resolution_shells = [
        {
            "resolution_low": s.resolution_low,
            "resolution_high": s.resolution_high,
            "completeness": s.completeness,
            "redundancy": getattr(s, 'redundancy', getattr(s, 'multiplicity', 0)),
            "i_sigma": s.i_sigma,
            "cc_half": s.cc_half,
            "r_merge": s.r_merge,
            "r_meas": s.r_meas,
        }
        for s in shells
    ]
    
    # Get outer shell values
    outer_i_sigma = shells[-1].i_sigma if shells else 0
    outer_cc_half = shells[-1].cc_half if shells else 0
    
    # Handle different parsed data types
    if hasattr(parsed_data, 'resolution_overall'):
        res_high = parsed_data.resolution_overall[1] if parsed_data.resolution_overall else 0
        res_low = parsed_data.resolution_overall[0] if parsed_data.resolution_overall else 0
    elif hasattr(parsed_data, 'resolution_range'):
        res_high = parsed_data.resolution_range[1] if parsed_data.resolution_range else 0
        res_low = parsed_data.resolution_range[0] if parsed_data.resolution_range else 0
    else:
        res_high = res_low = 0
    
    redundancy = getattr(parsed_data, 'overall_redundancy', 
                         getattr(parsed_data, 'overall_multiplicity', 0))
    
    metrics = DataQualityMetrics(
        resolution_high=res_high,
        resolution_low=res_low,
        completeness=parsed_data.overall_completeness,
        redundancy=redundancy,
        i_sigma=parsed_data.overall_i_sigma,
        i_sigma_outer=outer_i_sigma,
        cc_half=parsed_data.overall_cc_half,
        cc_half_outer=outer_cc_half,
        r_merge=parsed_data.overall_r_merge,
        r_meas=parsed_data.overall_r_meas,
    )
    
    return metrics, resolution_shells


def to_model_quality_metrics(parsed_data) -> Tuple[ModelQualityMetrics, List[dict]]:
    """Convert parsed PHENIX data to ModelQualityMetrics and refinement cycles."""
    refinement_cycles = [
        {"cycle": c.cycle, "r_work": c.r_work, "r_free": c.r_free}
        for c in parsed_data.cycles
    ]
    
    metrics = ModelQualityMetrics(
        r_work=parsed_data.r_work,
        r_free=parsed_data.r_free,
        r_gap=parsed_data.r_free_r_work_gap,
        resolution=parsed_data.resolution,
        ramachandran_favored=parsed_data.geometry.ramachandran_favored,
        ramachandran_outliers=parsed_data.geometry.ramachandran_outliers,
        rotamer_outliers=parsed_data.geometry.rotamer_outliers,
        clashscore=parsed_data.geometry.clashscore,
        molprobity_score=parsed_data.geometry.molprobity_score,
        bond_rmsd=parsed_data.geometry.bond_rmsd,
        angle_rmsd=parsed_data.geometry.angle_rmsd,
        average_b_factor=parsed_data.average_b_factor,
    )
    
    return metrics, refinement_cycles


def score_data_quality(parsed_data) -> float:
    """Score parsed data for candidate selection (higher = better)."""
    score = 0.0
    score += parsed_data.overall_completeness  # 0-100
    score += parsed_data.overall_cc_half * 100  # 0-100
    score += min(parsed_data.overall_i_sigma, 50)  # Cap at 50
    if parsed_data.shells:
        score += 20  # Bonus for having shell data
    return score


def select_best_candidate(candidates: List[Tuple[Path, any, float]]) -> Tuple[Path, any]:
    """Select best candidate from parsed files by score."""
    if not candidates:
        return None, None
    candidates.sort(key=lambda x: x[2], reverse=True)
    best = candidates[0]
    log.info(f"Selected best candidate: {best[0].name} (score: {best[2]:.1f})")
    return best[0], best[1]


def process_dataset(
    input_dir: Path,
    output_dir: Path,
    export_json: bool = False,
    dataset_name: Optional[str] = None,
    strict: bool = False,
) -> ProcessResult:
    """Process a dataset directory and generate reports."""
    
    result = ProcessResult()
    result.dataset_name = safe_slug(dataset_name or input_dir.name)
    
    files = find_files(input_dir)
    log.info(f"Discovered files: {files.summary()}")
    
    if files.is_empty():
        if strict:
            result.warnings.append("No crystallography files found (strict mode)")
            return result
        log.warning("No crystallography files found. Generating demo report...")
        html_path, json_path = generate_demo_report(str(output_dir))
        result.html_path = html_path
        result.json_path = json_path
        result.warnings.append("No files found - generated demo report")
        return result
    
    # Parse and collect data
    data_metrics = None
    model_metrics = None
    resolution_shells = []
    refinement_cycles = []
    space_group = ""
    unit_cell = ""
    wavelength = 0.0
    
    # Parse XDS data - collect all candidates and pick best
    xds_candidates = []
    for xds_file in files.xds:
        try:
            parser = XDSParser()
            data = parser.parse(str(xds_file))
            score = score_data_quality(data)
            xds_candidates.append((xds_file, data, score))
            log.debug(f"Parsed {xds_file.name}: score={score:.1f}")
        except Exception as e:
            log.warning(f"Could not parse {xds_file}: {e}")
            result.warnings.append(f"Parse failed: {xds_file.name}")
    
    if xds_candidates:
        best_path, best_data = select_best_candidate(xds_candidates)
        if best_data:
            space_group = best_data.space_group or space_group
            unit_cell = best_data.unit_cell or unit_cell
            wavelength = best_data.wavelength or wavelength
            data_metrics, resolution_shells = to_data_quality_metrics(best_data, best_data.shells)
    
    # Parse AIMLESS data if no XDS
    if not data_metrics and files.aimless:
        aimless_candidates = []
        for aimless_file in files.aimless:
            try:
                parser = AimlessParser()
                data = parser.parse(str(aimless_file))
                score = score_data_quality(data)
                aimless_candidates.append((aimless_file, data, score))
            except Exception as e:
                log.warning(f"Could not parse {aimless_file}: {e}")
                result.warnings.append(f"Parse failed: {aimless_file.name}")
        
        if aimless_candidates:
            best_path, best_data = select_best_candidate(aimless_candidates)
            if best_data:
                space_group = best_data.space_group or space_group
                unit_cell = best_data.unit_cell or unit_cell
                wavelength = best_data.wavelength or wavelength
                data_metrics, resolution_shells = to_data_quality_metrics(best_data, best_data.shells)
    
    # Parse PHENIX data - pick best by R-free
    phenix_candidates = []
    for phenix_file in files.phenix:
        try:
            parser = PhenixParser()
            data = parser.parse(str(phenix_file))
            # Score by lower R-free is better
            score = 100 - (data.r_free * 100) if data.r_free else 0
            if data.cycles:
                score += 20
            phenix_candidates.append((phenix_file, data, score))
        except Exception as e:
            log.warning(f"Could not parse {phenix_file}: {e}")
            result.warnings.append(f"Parse failed: {phenix_file.name}")
    
    if phenix_candidates:
        best_path, best_data = select_best_candidate(phenix_candidates)
        if best_data:
            model_metrics, refinement_cycles = to_model_quality_metrics(best_data)
    
    # Check strict mode requirements
    if strict and not data_metrics:
        result.warnings.append("No valid data quality files parsed (strict mode)")
        return result
    
    # Generate demo data if nothing parsed
    if not data_metrics and not model_metrics:
        log.warning("No valid files parsed. Generating demo report...")
        html_path, json_path = generate_demo_report(str(output_dir))
        result.html_path = html_path
        result.json_path = json_path
        result.warnings.append("No valid data - generated demo report")
        return result
    
    # Generate report
    generator = ReportGenerator()
    generator.load_data(
        data_metrics=data_metrics,
        model_metrics=model_metrics,
        resolution_shells=resolution_shells,
        refinement_cycles=refinement_cycles,
        space_group=space_group,
        unit_cell=unit_cell,
        wavelength=wavelength,
        dataset_name=result.dataset_name,
    )
    
    # Create output files with safe naming
    output_name = safe_slug(result.dataset_name) or "report"
    result.html_path = generator.generate_html_report(output_dir / f"{output_name}.html")
    
    if export_json:
        result.json_path = generator.export_json(output_dir / f"{output_name}.json")
    
    # Get verdict from the SAME generator that has the data
    result.verdict = generator.analyzer.get_overall_verdict()
    result.recommendations = [
        r.message for r in generator.analyzer.recommendations
        if r.type != RecommendationType.GO
    ]
    
    return result


@click.command()
@click.option(
    '--input', '-i', 'input_path',
    type=click.Path(exists=True),
    help='Input directory containing crystallography output files'
)
@click.option(
    '--out', '-o', 'output_path',
    type=click.Path(),
    default='./reports',
    help='Output directory for reports (default: ./reports)'
)
@click.option(
    '--json', 'export_json',
    is_flag=True,
    default=False,
    help='Also export FAIR-compliant JSON data'
)
@click.option(
    '--demo',
    is_flag=True,
    default=False,
    help='Generate a demo report with sample data'
)
@click.option(
    '--name', '-n', 'dataset_name',
    type=str,
    default=None,
    help='Name for the dataset (default: directory name)'
)
@click.option(
    '--strict',
    is_flag=True,
    default=False,
    help='Strict mode: fail if no valid crystallography files found'
)
@click.option(
    '--verbose', '-v',
    is_flag=True,
    default=False,
    help='Enable verbose logging'
)
@click.option(
    '--quiet', '-q',
    is_flag=True,
    default=False,
    help='Suppress all output except errors'
)
@click.version_option(version='1.0.0', prog_name='xrayqc')
def main(input_path, output_path, export_json, demo, dataset_name, strict, verbose, quiet):
    """
    XrayQC - Crystal-to-Structure Quality Dashboard
    
    Analyze crystallography outputs and generate quality reports.
    
    Examples:
    
        \b
        # Process a dataset directory
        xrayqc --input ./dataset/ --out ./reports/
        
        \b
        # Generate report with JSON export
        xrayqc --input ./dataset/ --out ./reports/ --json
        
        \b
        # Generate demo report
        xrayqc --demo --out ./reports/
        
        \b
        # Strict mode (fail if no valid files)
        xrayqc --input ./dataset/ --out ./reports/ --strict
    """
    # Configure logging
    if quiet:
        log.setLevel(logging.ERROR)
    elif verbose:
        log.setLevel(logging.DEBUG)
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter('%(levelname)s: %(message)s'))
        log.addHandler(handler)
    else:
        log.setLevel(logging.INFO)
    
    output_dir = Path(output_path)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    if demo:
        if not quiet:
            click.echo("Generating demo report...")
        html_path, json_path = generate_demo_report(str(output_dir))
        if not quiet:
            click.echo(f"\n✓ Demo report generated:")
            click.echo(f"  HTML: {html_path}")
            if json_path:
                click.echo(f"  JSON: {json_path}")
        return
    
    if not input_path:
        click.echo("Error: Please provide --input directory or use --demo", err=True)
        sys.exit(1)
    
    input_dir = Path(input_path)
    
    if not quiet:
        click.echo(f"Processing: {input_dir}")
        click.echo(f"Output to: {output_dir}")
    
    # Process dataset and get result
    result = process_dataset(
        input_dir,
        output_dir,
        export_json=export_json,
        dataset_name=dataset_name,
        strict=strict,
    )
    
    # Handle strict mode failures
    if strict and not result.html_path:
        for warning in result.warnings:
            click.echo(f"Error: {warning}", err=True)
        sys.exit(3)
    
    # Print warnings
    if verbose:
        for warning in result.warnings:
            click.secho(f"  ⚠ {warning}", fg='yellow')
    
    if not quiet and result.html_path:
        click.echo(f"\n✓ Report generated successfully!")
        click.echo(f"  HTML: {result.html_path}")
        if result.json_path:
            click.echo(f"  JSON: {result.json_path}")
        
        # Print verdict from the actual processed data
        if result.verdict == RecommendationType.GO:
            click.secho("\n  ✓ VERDICT: Ready for refinement", fg='green', bold=True)
        elif result.verdict == RecommendationType.CAUTION:
            click.secho("\n  ⚠ VERDICT: Proceed with caution", fg='yellow', bold=True)
            for rec in result.recommendations[:3]:  # Show top 3
                click.echo(f"    • {rec}")
        else:
            click.secho("\n  ✕ VERDICT: Review required", fg='red', bold=True)
            for rec in result.recommendations[:3]:
                click.echo(f"    • {rec}")


if __name__ == '__main__':
    main()
