import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any, List
import re
import pandas as pd
import numpy as np

# ReportLab Imports
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet

from od_matrix_app.repositories.unit_of_work import UnitOfWork
from od_matrix_app.database.models import ForecastScenario, ForecastResult, Zone, ODMatrix
from od_matrix_app.export.exceptions import ExportError, DataCorruptionError

logger = logging.getLogger(__name__)

class ExportService:
    """
    Service for exporting Forecasting Results to external files (Excel, GeoJSON, PDF).
    Handles file management, data retrieval, and formatting.
    """
    
    def __init__(self, uow_factory=None):
        """
        Initialize ExportService.
        
        Args:
            uow_factory: Optional factory to create UnitOfWork. If None, uses default.
        """
        self.uow_factory = uow_factory or UnitOfWork
        
        # Base export directory: ~/.od_matrix_estimator/exports
        self.export_base = Path.home() / ".od_matrix_estimator" / "exports"
        self.export_base.mkdir(parents=True, exist_ok=True)

    def _fetch_scenario_data(self, scenario_id: int) -> Dict[str, Any]:
        """
        Retrieve all necessary data for export within a single transaction.
        Returns a dictionary containing DTOs and metadata.
        """
        with self.uow_factory() as uow:
            scenario = uow.forecast_scenarios.get_by_id(scenario_id)
            if not scenario:
                raise ValueError(f"Scenario {scenario_id} not found")
            
            project = uow.projects.get_by_id(scenario.project_id)
            if not project:
                raise ValueError(f"Project for scenario {scenario_id} not found") 
                
            result = uow.forecast_results.get_by_scenario(scenario_id)
            if not result:
                raise ValueError(f"No forecast results found for Scenario {scenario_id}. Run forecast first.")
                
            zones = uow.zones.get_by_project(scenario.project_id)
            factors = uow.growth_factors.get_by_scenario(scenario_id)
            
            base_matrix_obj = uow.od_matrices.get_by_id(scenario.base_matrix_id)
            forecast_matrix_obj = uow.od_matrices.get_by_id(result.forecasted_matrix_id)
            
            if not base_matrix_obj or not forecast_matrix_obj:
                raise DataCorruptionError(f"Matrix data missing for Scenario {scenario_id}")

            # Capture Data to DTOs/Dicts
            meta_data = {
                "Project": project.name,
                "Scenario": scenario.name,
                "Base Year": getattr(scenario, 'base_year', 'N/A'),
                "Target Year": getattr(scenario, 'target_year', 'N/A'),
                "Method": scenario.forecast_method,
                "Export Timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "Software": "OD Matrix Estimator v1.0",
                "Convergence Status": getattr(result, 'convergence_status', "N/A"),
                "Iterations": result.convergence_iterations
            }
            
            export_info = {
                "proj_name": project.name,
                "scen_name": scenario.name,
                "proj_id": project.id
            }

            try:
                base_arr = self._parse_matrix(base_matrix_obj)
                forecast_arr = self._parse_matrix(forecast_matrix_obj)
            except Exception as e:
                raise DataCorruptionError(f"Matrix parsing failed: {str(e)}") from e

            # Zones DTO
            zones_dto = []
            for z in zones:
                zones_dto.append({
                    'id': z.id,
                    'zone_id': z.zone_id,
                    'name': z.name,
                    'type': z.zone_type,
                    'base_prod': z.production,
                    'base_attr': z.attraction,
                    'centroid_x': z.centroid_x,
                    'centroid_y': z.centroid_y
                })
            
            # Factors DTO
            factors_dto = []
            for f in factors:
                factors_dto.append({
                    'zone_id': f.zone_id, # This is PK
                    'p_factor': f.production_factor,
                    'a_factor': f.attraction_factor
                })
                
            return {
                "meta_data": meta_data,
                "export_info": export_info,
                "base_arr": base_arr,
                "forecast_arr": forecast_arr,
                "zones_dto": zones_dto,
                "factors_dto": factors_dto
            }

    def export_excel(self, scenario_id: int, output_dir: Optional[Path] = None) -> Path:
        """Export Scenario results to multi-sheet Excel file."""
        data = self._fetch_scenario_data(scenario_id)
        
        output_path = self._get_output_path(
            data["export_info"]["proj_name"], 
            data["export_info"]["scen_name"], 
            "xlsx", 
            data["export_info"]["proj_id"], 
            output_dir
        )
        
        try:
            with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
                self._write_metadata_dict(writer, data["meta_data"])
                self._write_matrix_sheet(writer, data["base_arr"], data["zones_dto"], "Base Matrix (2024)")
                self._write_matrix_sheet(writer, data["forecast_arr"], data["zones_dto"], "Forecast Matrix (2030)")
                self._write_demographics_dto(writer, data["zones_dto"], data["factors_dto"], data["base_arr"], data["forecast_arr"])
                self._write_comparison(writer, data["base_arr"], data["forecast_arr"], data["meta_data"])
                
            logger.info(f"Exported Excel to {output_path}")
            return output_path
        except (OSError, IOError) as e:
            raise ExportError(f"Failed to write Excel file: {str(e)}") from e
        except Exception as e:
            raise ExportError(f"Unexpected error during export: {str(e)}") from e

    def export_pdf(self, scenario_id: int, output_dir: Optional[Path] = None) -> Path:
        """Export Scenario Summary to PDF."""
        data = self._fetch_scenario_data(scenario_id)
        
        output_path = self._get_output_path(
            data["export_info"]["proj_name"], 
            data["export_info"]["scen_name"], 
            "pdf", 
            data["export_info"]["proj_id"], 
            output_dir
        )
        
        try:
            doc = SimpleDocTemplate(str(output_path), pagesize=letter)
            story = []
            styles = getSampleStyleSheet()
            
            # Title
            story.append(Paragraph(f"Forecasting Report: {data['export_info']['scen_name']}", styles['Title']))
            story.append(Paragraph(f"Project: {data['export_info']['proj_name']}", styles['Heading2']))
            story.append(Spacer(1, 12))
            
            # Metadata Table
            meta = data["meta_data"]
            meta_data_table = [[k, str(v)] for k, v in meta.items()]
            t = Table(meta_data_table, colWidths=[150, 300])
            t.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (0, -1), colors.lightgrey),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('PADDING', (0, 0), (-1, -1), 6),
            ]))
            story.append(t)
            story.append(Spacer(1, 24))
            
            # Comparison Summary
            story.append(Paragraph("Comparison Summary", styles['Heading2']))
            base_total = data["base_arr"].sum()
            forecast_total = data["forecast_arr"].sum()
            growth = ((forecast_total - base_total) / base_total * 100) if base_total > 0 else 0
            
            comp_data = [
                ["Metric", "Base", "Forecast", "Change"],
                ["Total Trips", f"{base_total:.0f}", f"{forecast_total:.0f}", f"{growth:+.1f}%"]
            ]
            t2 = Table(comp_data, colWidths=[150, 100, 100, 100])
            t2.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('ALIGN', (1, 0), (-1, -1), 'RIGHT'),
            ]))
            story.append(t2)
            
            # Build PDF
            doc.build(story)
            logger.info(f"Exported PDF to {output_path}")
            return output_path
            
        except ImportError:
            raise ExportError("ReportLab is not installed.")
        except (OSError, IOError) as e:
            raise ExportError(f"Failed to write PDF file: {str(e)}") from e
        except Exception as e:
            raise ExportError(f"Unexpected error during PDF export: {str(e)}") from e

    def _write_metadata_dict(self, writer, meta_data: Dict):
        df = pd.DataFrame(list(meta_data.items()), columns=["Key", "Value"])
        df.to_excel(writer, sheet_name="Metadata", index=False)
        
    def _write_matrix_sheet(self, writer, matrix_data: np.ndarray, zones_dto: List[Dict], sheet_name: str):
        # Sort by Logical ID
        sorted_zones = sorted(zones_dto, key=lambda z: z['zone_id'])
        labels = [f"{z['zone_id']} - {z['name']}" if z['name'] else str(z['zone_id']) for z in sorted_zones]
        
        df = pd.DataFrame(matrix_data, columns=labels, index=labels)
        df['Total'] = df.sum(axis=1)
        col_sums = df.sum(axis=0)
        col_sums.name = 'Total'
        df = pd.concat([df, col_sums.to_frame().T])
        df.to_excel(writer, sheet_name=sheet_name)
        
    def _write_demographics_dto(self, writer, zones_dto, factors_dto, base_mx, forecast_mx):
        sorted_zones = sorted(zones_dto, key=lambda z: z['zone_id'])
        # Factor map by PK
        f_map = {f['zone_id']: f for f in factors_dto}
        
        base_P = base_mx.sum(axis=1)
        base_A = base_mx.sum(axis=0)
        target_P = forecast_mx.sum(axis=1)
        target_A = forecast_mx.sum(axis=0)
        
        rows = []
        for i, z in enumerate(sorted_zones):
            f = f_map.get(z['id'])
            rows.append({
                "Zone ID": z['zone_id'],
                "Zone Name": z['name'],
                "Type": z['type'],
                "Base Production": base_P[i],
                "Base Attraction": base_A[i],
                "Growth Factor P": f['p_factor'] if f else 1.0,
                "Growth Factor A": f['a_factor'] if f else 1.0,
                "Target Production": target_P[i],
                "Target Attraction": target_A[i]
            })
        pd.DataFrame(rows).to_excel(writer, sheet_name="Zone Demographics", index=False)
        
    def _write_comparison(self, writer, base_mx, forecast_mx, meta_data):
        base_total = base_mx.sum()
        forecast_total = forecast_mx.sum()
        change = forecast_total - base_total
        pct = (change / base_total * 100) if base_total > 0 else 0
        
        rows = [
            {"Metric": "Total Trips", "Base": base_total, "Forecast": forecast_total, "Change": change, "% Change": f"{pct:.1f}%"},
            {"Metric": "Avg Trip Length", "Base": "N/A", "Forecast": "N/A", "Change": "-", "% Change": "-"},
            {"Metric": "Convergence", "Base": "-", "Forecast": meta_data["Convergence Status"], "Change": "-", "% Change": "-"}
        ]
        pd.DataFrame(rows).to_excel(writer, sheet_name="Comparison Summary", index=False)

    def export_geojson(self, scenario_id: int, output_dir: Optional[Path] = None) -> Path:
        """
        Export Zone Centroids to GeoJSON Point features.
        """
        data = self._fetch_scenario_data(scenario_id)
        zones_dto = data["zones_dto"]
        
        if not zones_dto:
            raise ValueError(f"No zones found for Project {data['export_info']['proj_id']}")
        
        features = []
        for z in zones_dto:
            # Note: DTO uses 'centroid_x', 'centroid_y'
            # Check availability
            if z['centroid_x'] is not None and z['centroid_y'] is not None:
                features.append({
                    "type": "Feature",
                    "geometry": {
                        "type": "Point",
                        "coordinates": [z['centroid_x'], z['centroid_y']]
                    },
                    "properties": {
                        "zone_id": z['zone_id'],
                        "name": z['name'] or f"Zone {z['zone_id']}",
                        "type": z['type'],
                        "base_production": z['base_prod'],
                        "base_attraction": z['base_attr']
                    }
                })
        
        geojson_data = {
            "type": "FeatureCollection",
            "metadata": {
                "generated_by": "OD Matrix Estimator",
                "project": data['export_info']['proj_name'],
                "scenario": data['export_info']['scen_name'],
                "warning": "Contains Centroids ONLY. Polygon boundaries not available in current schema."
            },
            "features": features
        }
        
        output_path = self._get_output_path(
            data['export_info']['proj_name'], 
            data['export_info']['scen_name'], 
            "geojson", 
            data['export_info']['proj_id'], 
            output_dir
        )
        
        try:
            with open(output_path, 'w') as f:
                json.dump(geojson_data, f, indent=2)
            logger.info(f"Exported GeoJSON to {output_path}")
            return output_path
        except (OSError, IOError) as e:
            raise ExportError(f"Failed to write GeoJSON file: {str(e)}") from e

    def _parse_matrix(self, matrix_obj) -> np.ndarray:
        """Parse matrix list-of-lists structure."""
        if not matrix_obj or not matrix_obj.matrix_data:
            return np.array([[]])
        try:
            data = matrix_obj.matrix_data
            if not isinstance(data, list):
                raise ValueError("Matrix data must be a list")
            arr = np.array(data)
            if arr.ndim != 2:
                # Handle empty list case [] -> 1D
                if arr.size == 0:
                    return np.array([[]])
                raise ValueError("Matrix must be 2D")
            return arr
        except Exception:
            raise ValueError("Invalid matrix data structure")

    def _get_output_path(self, proj_name, scen_name, ext, proj_id, output_dir=None):
        """Generate safe output path."""
        # Truncate very long names to avoid OS errors (simple truncation)
        safe_proj = re.sub(r'[^a-zA-Z0-9]', '_', proj_name)[:50]
        safe_scen = re.sub(r'[^a-zA-Z0-9]', '_', scen_name)[:50]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{safe_proj}_{safe_scen}_{timestamp}.{ext}"
        
        if output_dir:
            return output_dir / filename
            
        # Default: ~/.od_matrix_estimator/exports/{project_id}/
        target_dir = self.export_base / str(proj_id)
        target_dir.mkdir(parents=True, exist_ok=True)
        return target_dir / filename
