
"""
Export Service
==============

Handles export of OD matrices, validation results, and reports.
"""

from pathlib import Path
import pandas as pd
import numpy as np
import logging

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

from typing import Optional, Dict
from dataclasses import dataclass

from od_matrix_app.repositories.unit_of_work import UnitOfWork
from od_matrix_app.database.models import ODMatrix

logger = logging.getLogger(__name__)

@dataclass
class MatrixMetadata:
    """Metadata for export if matrix not in DB."""
    project_name: str
    location: str
    year: int
    matrix_type: str
    method: str
    created_at: str
    parameters: Optional[Dict] = None


class ExportService:
    """Service for exporting analysis results."""
    
    def __init__(self, uow=None):
        self._uow = uow
    
    def export_od_matrix_excel(
        self, 
        project_id: int, 
        output_path: str,
        matrix_id: int = None,
        matrix_data: np.ndarray = None,
        metadata: MatrixMetadata = None
    ) -> Path:
        """
        Export OD matrix to Excel with metadata and formatting.
        
        Must provide either matrix_id OR (matrix_data AND metadata).
        
        Args:
            project_id: Project ID
            output_path: Destination path
            matrix_id: Optional DB ID
            matrix_data: Optional NumPy array
            metadata: Optional metadata object
            
        Returns:
            Path: Path to created Excel file
        """
        logger.info(f"Exporting Matrix to {output_path}")
        
        with UnitOfWork() as uow:
            # 1. Fetch Project & Zones
            project = uow.projects.get_by_id(project_id)
            zones = uow.zones.get_by_project(project_id)
            zones = sorted(zones, key=lambda z: z.zone_id)
            
            # 2. Resolve Data source
            if matrix_id:
                od_matrix = uow.od_matrices.get_by_id(matrix_id)
                if not od_matrix:
                    raise ValueError(f"Matrix {matrix_id} not found")
                T = od_matrix.get_matrix_as_numpy()
                mata_dict = {
                    'Project': [project.name],
                    'Location': [project.location],
                    'Analysis Year': [project.analysis_year],
                    'Matrix Type': [od_matrix.matrix_type],
                    'Method Used': [od_matrix.method_used],
                    'Total Trips': [od_matrix.total_trips],
                    'Matrix ID': [od_matrix.id],
                    'Created At': [od_matrix.created_at]
                }
                params = od_matrix.parameters
            elif matrix_data is not None and metadata is not None:
                T = matrix_data
                mata_dict = {
                    'Project': [project.name],  # Uses DB project name
                    'Location': [project.location], # Uses DB project location
                    'Analysis Year': [metadata.year],
                    'Matrix Type': [metadata.matrix_type],
                    'Method Used': [metadata.method],
                    'Total Trips': [np.sum(T)],
                    'Matrix ID': ["Not Saved (Preview)"],
                    'Created At': [metadata.created_at]
                }
                params = metadata.parameters or {}
            else:
                raise ValueError("Must provide matrix_id OR matrix_data + metadata")

            # 3. Prepare DataFrame
            zone_names = [z.name for z in zones]
            zone_ids = [z.zone_id for z in zones]
            
            df = pd.DataFrame(T, index=zone_names, columns=zone_names)
            
            # Add Totals
            df['Total Production'] = df.sum(axis=1)
            df.loc['Total Attraction'] = df.sum(axis=0)
            
            # 3. Write Excel
            output_file = Path(output_path)
            
            with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
                # Sheet 1: OD Matrix
                df.to_excel(writer, sheet_name='OD_Matrix')
                
                # Formatting
                try:
                    import openpyxl
                    from openpyxl.formatting.rule import ColorScaleRule
                    
                    workbook = writer.book
                    worksheet = writer.sheets['OD_Matrix']
                    
                    # Number definition: integers with thousand separator
                    number_format = '#,##0'
                    
                    for row in worksheet.iter_rows(min_row=2):
                        for cell in row:
                            if isinstance(cell.value, (int, float)):
                                cell.number_format = number_format
                                
                    # Heatmap (Conditional Formatting)
                    # Apply to matrix data area only (excluding totals if possible, or just whole sheet)
                    # Data range: B2 to (N+1)(N+1) where N is num zones.
                    last_col = len(zone_names) + 1 # +1 for index column
                    last_row = len(zone_names) + 1 # +1 for header row
                    
                    data_range = f'B2:{openpyxl.utils.get_column_letter(last_col)}{last_row}'
                    
                    rule = ColorScaleRule(
                        start_type='min', start_color='FFFFFF',
                        mid_type='percentile', mid_value=50, mid_color='FFFF99',
                        end_type='max', end_color='FF6666'
                    )
                    worksheet.conditional_formatting.add(data_range, rule)
                    
                    # Adjust column widths
                    for col in worksheet.columns:
                        max_length = 0
                        column = col[0].column_letter # Get the column name
                        for cell in col:
                            if cell.value:
                                try:
                                    if len(str(cell.value)) > max_length:
                                        max_length = len(str(cell.value))
                                except:
                                    pass
                        adjusted_width = (max_length + 2) * 1.05
                        worksheet.column_dimensions[column].width = adjusted_width
                        
                except Exception as e:
                    logger.warning(f"Could not apply Excel formatting: {e}")
                
                # Sheet 2: Metadata
                pd.DataFrame(mata_dict).to_excel(writer, sheet_name='Metadata', index=False)
                
                # Sheet 3: Parameters
                if params:
                    params_df = pd.DataFrame([
                        {'Parameter': k, 'Value': v} 
                        for k, v in params.items()
                    ])
                    params_df.to_excel(writer, sheet_name='Parameters', index=False)
                    
                # Sheet 4: Zones
                zone_summary = pd.DataFrame({
                    'Zone ID': zone_ids,
                    'Zone Name': zone_names,
                    'Production': [z.production for z in zones],
                    'Attraction': [z.attraction for z in zones],
                    'Zone Type': [z.zone_type for z in zones]
                })
                zone_summary.to_excel(writer, sheet_name='Zones', index=False)
                
            return output_file

    def export_od_matrix_csv(
        self, 
        project_id: int, 
        matrix_id: int, 
        output_path: str
    ) -> Path:
        """Export OD matrix to CSV (just the matrix values and headers)."""
        with UnitOfWork() as uow:
            od_matrix = uow.od_matrices.get_by_id(matrix_id)
            zones = uow.zones.get_by_project(project_id)
            zones = sorted(zones, key=lambda z: z.zone_id)
            
            if not od_matrix:
                raise ValueError(f"Matrix {matrix_id} not found")
                
            T = od_matrix.get_matrix_as_numpy()
            zone_names = [z.name for z in zones]
            
            df = pd.DataFrame(T, index=zone_names, columns=zone_names)
            
            # Simple clean CSV
            df.to_csv(output_path)
            return Path(output_path)

    # ==========================================
    # FORECAST EXPORT METHODS (Added Phase 2)
    # ==========================================

    def export_forecast_complete(
        self,
        project_id: int,
        forecast_scenario_id: int,
        output_path: str
    ) -> str:
        logger.info(f"Exporting complete forecast results to {output_path}")
        
        from od_matrix_app.repositories.unit_of_work import UnitOfWork
        from od_matrix_app.services.forecast_service import ForecastService
        from contextlib import contextmanager
        
        @contextmanager
        def _get_uow_context():
            if hasattr(self, '_uow') and self._uow:
                yield self._uow
            else:
                with UnitOfWork() as uow_new:
                    yield uow_new
        
        with _get_uow_context() as uow:
            scenario = uow.forecast_scenarios.get_by_id(forecast_scenario_id)
            if not scenario:
                raise ValueError(f"Forecast scenario {forecast_scenario_id} not found")
            
            project = uow.projects.get_by_id(project_id)
            base_matrix = scenario.base_matrix
            forecast_matrix = scenario.result.forecasted_matrix
            
            forecast_service = ForecastService(uow)
            
            logger.info("Running forecast assignment for link volumes...")
            assignment_results = forecast_service.run_forecast_assignment(
                project_id=project_id,
                forecast_scenario_id=forecast_scenario_id,
                assignment_method='aon',
                peak_hour_factor=0.1
            )
            
            logger.info("Generating desire line data...")
            desire_lines = forecast_service.get_desire_line_data(
                project_id=project_id,
                base_matrix_id=scenario.base_matrix.id,
                forecast_matrix_id=scenario.result.forecasted_matrix.id
            )
            
            wb = openpyxl.Workbook()
            ws_default = wb.active
            wb.remove(ws_default)
            
            self._create_scenario_info_sheet(wb, scenario, project)
            self._create_matrix_sheet(wb, base_matrix, "Base Matrix (2024)")
            self._create_matrix_sheet(wb, forecast_matrix, "Forecast Matrix (2029)")
            
            logger.info("Creating Link Volumes sheet...")
            self._create_link_volumes_sheet(wb, assignment_results)
            
            logger.info("Creating Desire Lines sheet...")
            self._create_desire_lines_sheet(wb, desire_lines)
            
            self._create_network_metrics_sheet(wb, assignment_results)
            
            logger.info("Generating mitigation suggestions...")
            from od_matrix_app.services.mitigation_service import MitigationService
            mitigation_service = MitigationService()
            suggestions = mitigation_service.suggest_improvements(
                assignment_results['link_volumes']
            )
            mitigation_dict = mitigation_service.export_to_dict(suggestions)
            mitigation_summary = mitigation_service.get_summary_statistics(suggestions)
            
            logger.info("Creating Mitigation Suggestions sheet...")
            self._create_mitigation_sheet(wb, mitigation_dict, mitigation_summary)
            
            wb.save(output_path)
            logger.info(f"✓ Excel exported successfully: {output_path}")
            
            return output_path

    def _create_link_volumes_sheet(self, wb, assignment_results):
        ws = wb.create_sheet("Link Volumes (2029)")
        forecast_year = assignment_results.get('forecast_year', 2029)
        
        ws.merge_cells('A1:I1')
        title_cell = ws['A1']
        title_cell.value = f"VOLUME RUAS JARINGAN TAHUN {forecast_year}"
        title_cell.font = Font(size=14, bold=True)
        title_cell.alignment = Alignment(horizontal='center')
        
        ws.row_dimensions[2].height = 5
        
        headers = [
            'Link ID', 'From Node', 'To Node', 'Nama Ruas',
            'Panjang (km)', 'Kapasitas (veh/jam)', 
            f'Volume {forecast_year} (veh/jam)', 'V/C Ratio', 'LOS'
        ]
        
        for col, header in enumerate(headers, start=1):
            cell = ws.cell(row=3, column=col, value=header)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
            cell.alignment = Alignment(horizontal='center', wrap_text=True)
        
        link_volumes = assignment_results.get('link_volumes', [])
        for row_idx, link in enumerate(link_volumes, start=4):
            ws.cell(row=row_idx, column=1, value=link['link_id'])
            ws.cell(row=row_idx, column=2, value=link['from_node'])
            ws.cell(row=row_idx, column=3, value=link['to_node'])
            ws.cell(row=row_idx, column=4, value=link['name'])
            ws.cell(row=row_idx, column=5, value=round(link['length_km'], 2))
            ws.cell(row=row_idx, column=6, value=round(link.get('capacity', 0), 0))
            ws.cell(row=row_idx, column=7, value=round(link.get('volume_2029', 0), 0))
            
            vc_cell = ws.cell(row=row_idx, column=8, value=round(link['vc_ratio'], 3))
            vc_cell.number_format = '0.000'
            
            los_cell = ws.cell(row=row_idx, column=9, value=link['los'])
            los_cell.fill = self._get_los_fill(link['los'])
            los_cell.font = Font(bold=True)
            los_cell.alignment = Alignment(horizontal='center')
        
        ws.column_dimensions['A'].width = 10
        ws.column_dimensions['B'].width = 12
        ws.column_dimensions['C'].width = 12
        ws.column_dimensions['D'].width = 30
        ws.column_dimensions['E'].width = 15
        ws.column_dimensions['F'].width = 20
        ws.column_dimensions['G'].width = 25
        ws.column_dimensions['H'].width = 12
        ws.column_dimensions['I'].width = 8
        
        last_row = len(link_volumes) + 4
        metrics = assignment_results.get('network_metrics', {})
        
        ws.cell(row=last_row + 2, column=1, value="RINGKASAN KINERJA JARINGAN").font = Font(bold=True, size=12)
        ws.cell(row=last_row + 3, column=1, value="Rata-rata V/C:")
        ws.cell(row=last_row + 3, column=2, value=round(metrics.get('avg_vc', 0), 3))
        ws.cell(row=last_row + 4, column=1, value="V/C Maksimum:")
        ws.cell(row=last_row + 4, column=2, value=round(metrics.get('max_vc', 0), 3))
        ws.cell(row=last_row + 5, column=1, value="Ruas Terkongestsi (V/C > 0.85):")
        ws.cell(row=last_row + 5, column=2, value=metrics.get('congested_links', 0))

    def _create_desire_lines_sheet(self, wb, desire_lines):
        ws = wb.create_sheet("Desire Lines")
        
        ws.merge_cells('A1:M1')
        title_cell = ws['A1']
        title_cell.value = "DATA DESIRE LINES UNTUK VISUALISASI QGIS"
        title_cell.font = Font(size=14, bold=True)
        title_cell.alignment = Alignment(horizontal='center')
        
        ws.row_dimensions[2].height = 5
        
        headers = [
            'Origin Zone ID', 'Origin Zone Name', 'Origin X', 'Origin Y',
            'Destination Zone ID', 'Destination Zone Name', 'Destination X', 'Destination Y',
            'Volume 2024 (trips)', 'Volume 2029 (trips)', 
            'Perubahan (trips)', 'Perubahan (%)', 'Kategori Magnitudo'
        ]
        
        for col, header in enumerate(headers, start=1):
            cell = ws.cell(row=3, column=col, value=header)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="70AD47", end_color="70AD47", fill_type="solid")
            cell.alignment = Alignment(horizontal='center', wrap_text=True)
        
        for row_idx, dl in enumerate(desire_lines, start=4):
            ws.cell(row=row_idx, column=1, value=dl['origin_zone_id'])
            ws.cell(row=row_idx, column=2, value=dl['origin_zone_name'])
            ws.cell(row=row_idx, column=3, value=round(dl['origin_x'], 6))
            ws.cell(row=row_idx, column=4, value=round(dl['origin_y'], 6))
            ws.cell(row=row_idx, column=5, value=dl['destination_zone_id'])
            ws.cell(row=row_idx, column=6, value=dl['destination_zone_name'])
            ws.cell(row=row_idx, column=7, value=round(dl['destination_x'], 6))
            ws.cell(row=row_idx, column=8, value=round(dl['destination_y'], 6))
            ws.cell(row=row_idx, column=9, value=round(dl['volume_2024'], 0))
            ws.cell(row=row_idx, column=10, value=round(dl['volume_2029'], 0))
            ws.cell(row=row_idx, column=11, value=round(dl['change_absolute'], 0))
            ws.cell(row=row_idx, column=12, value=round(dl['change_percent'], 1))
            ws.cell(row=row_idx, column=13, value=dl['magnitude'])
        
        for col in range(1, 14):
            ws.column_dimensions[get_column_letter(col)].width = 18
        
        last_row = len(desire_lines) + 4
        ws.cell(row=last_row + 2, column=1, value="PANDUAN VISUALISASI DI QGIS:").font = Font(bold=True, size=12)
        instructions = [
            "1. Import file Excel ini ke QGIS (Layer > Add Layer > Add Spreadsheet Layer)",
            "2. Pilih sheet 'Desire Lines'",
            "3. Gunakan Processing Toolbox > Vector Creation > Points to Path",
            "4. Input: Origin X, Origin Y (start point)",
            "5. Input: Destination X, Destination Y (end point)",
            "6. Style: Line width proportional to 'Volume 2029'",
            "7. Color by 'Kategori Magnitudo': Minor=Grey, Medium=Blue, Major=Orange, Critical=Red"
        ]
        for i, instruction in enumerate(instructions, start=0):
            ws.cell(row=last_row + 3 + i, column=1, value=instruction)

    def _create_network_metrics_sheet(self, wb, assignment_results):
        ws = wb.create_sheet("Network Metrics")
        ws.merge_cells('A1:B1')
        ws['A1'].value = "RINGKASAN KINERJA JARINGAN"
        ws['A1'].font = Font(size=14, bold=True)
        ws['A1'].alignment = Alignment(horizontal='center')
        
        metrics = assignment_results.get('network_metrics', {})
        forecast_year = assignment_results.get('forecast_year', 2029)
        
        data_rows = [
            ("Tahun Proyeksi:", forecast_year),
            ("Total Trips:", round(assignment_results.get('total_trips', 0), 0)),
            ("TSTT (million veh-min):", round(assignment_results.get('tstt', 0), 3)),
            ("Rata-rata V/C:", round(metrics.get('avg_vc', 0), 3)),
            ("V/C Maksimum:", round(metrics.get('max_vc', 0), 3)),
            ("Ruas Terkongestsi (V/C > 0.85):", metrics.get('congested_links', 0)),
        ]
        
        for row_idx, (label, value) in enumerate(data_rows, start=3):
            ws.cell(row=row_idx, column=1, value=label).font = Font(bold=True)
            ws.cell(row=row_idx, column=2, value=value)
        
        ws.column_dimensions['A'].width = 30
        ws.column_dimensions['B'].width = 20

    def _get_los_fill(self, los: str) -> PatternFill:
        colors = {
            'A': '00B050', 'B': '92D050', 'C': 'FFFF00',
            'D': 'FFC000', 'E': 'FF0000', 'F': 'C00000'
        }
        color = colors.get(los, 'FFFFFF')
        return PatternFill(start_color=color, end_color=color, fill_type="solid")

    def _create_scenario_info_sheet(self, wb, scenario, project):
        ws = wb.create_sheet("Scenario Info")
        ws.column_dimensions['A'].width = 20
        ws.column_dimensions['B'].width = 40
        data = [
            ("Project Name", project.name),
            ("Scenario Name", scenario.name),
            ("Scenario ID", scenario.id),
            ("Description", scenario.description),
            ("Base Year", scenario.base_year),
            ("Target Year", scenario.target_year),
            ("Forecast Method", scenario.forecast_method),
            ("Base Matrix ID", scenario.base_matrix_id),
            ("Status", scenario.status)
        ]
        for row in data:
            ws.append(list(row))

    def _create_matrix_sheet(self, wb, matrix_obj, sheet_name):
        ws = wb.create_sheet(sheet_name)
        if not matrix_obj:
            ws['A1'] = "No Matrix Data"
            return
        data = matrix_obj.get_matrix_as_numpy()
        rows, cols = data.shape
        for r in range(rows):
            for c in range(cols):
                ws.cell(row=r+1, column=c+1, value=data[r, c])

    def _create_mitigation_sheet(self, wb, mitigation_dict, summary):
        """Create Mitigation Suggestions sheet."""
        from openpyxl.styles import Font, PatternFill, Alignment
        
        ws = wb.create_sheet("Mitigation Suggestions")
        
        # Title
        ws.merge_cells('A1:H1')
        title_cell = ws['A1']
        title_cell.value = "REKOMENDASI MITIGASI LALU LINTAS"
        title_cell.font = Font(size=14, bold=True)
        title_cell.alignment = Alignment(horizontal='center')
        
        # Summary section
        ws.cell(row=3, column=1, value="RINGKASAN").font = Font(bold=True, size=12)
        ws.cell(row=4, column=1, value=f"Total Ruas: {summary['total_links']}")
        ws.cell(row=4, column=3, value=f"Total Biaya: Rp {summary['total_cost_billions']:.2f} M")
        ws.cell(row=5, column=1, value=f"Total Lajur: {summary['total_lanes']}")
        ws.cell(row=5, column=3, value=f"Prioritas Tinggi: {summary['high_priority']}")
        
        # Headers
        headers = [
            'No', 'Nama Ruas', 'V/C', 'LOS', 'Target V/C',
            'Penambahan Lajur', 'Biaya (Juta Rp)', 'Prioritas', 'Keterangan'
        ]
        
        for col, header in enumerate(headers, start=1):
            cell = ws.cell(row=7, column=col, value=header)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="C00000", end_color="C00000", fill_type="solid")
            cell.alignment = Alignment(horizontal='center', wrap_text=True)
        
        # Data rows
        for row_idx, suggestion in enumerate(mitigation_dict, start=8):
            ws.cell(row=row_idx, column=1, value=row_idx - 7)
            ws.cell(row=row_idx, column=2, value=suggestion['link_name'])
            ws.cell(row=row_idx, column=3, value=suggestion['current_vc'])
            ws.cell(row=row_idx, column=4, value=suggestion['current_los'])
            ws.cell(row=row_idx, column=5, value=suggestion['target_vc'])
            ws.cell(row=row_idx, column=6, value=suggestion['lanes_to_add'])
            ws.cell(row=row_idx, column=7, value=suggestion['cost_estimate_millions'])
            ws.cell(row=row_idx, column=8, value=suggestion['priority'])
            ws.cell(row=row_idx, column=9, value=suggestion['remarks'])
            
            # Priority color coding
            priority_cell = ws.cell(row=row_idx, column=8)
            if suggestion['priority'] == 'Tinggi':
                priority_cell.fill = PatternFill(start_color="FF0000", end_color="FF0000", fill_type="solid")
            elif suggestion['priority'] == 'Sedang':
                priority_cell.fill = PatternFill(start_color="FFC000", end_color="FFC000", fill_type="solid")
            else:
                priority_cell.fill = PatternFill(start_color="92D050", end_color="92D050", fill_type="solid")
        
        # Column widths
        ws.column_dimensions['A'].width = 5
        ws.column_dimensions['B'].width = 25
        ws.column_dimensions['C'].width = 8
        ws.column_dimensions['D'].width = 6
        ws.column_dimensions['E'].width = 10
        ws.column_dimensions['F'].width = 15
        ws.column_dimensions['G'].width = 15
        ws.column_dimensions['H'].width = 10
        ws.column_dimensions['I'].width = 50
        
        logger.info(f"Mitigation sheet created with {len(mitigation_dict)} suggestions")

    def export_comparison(
        self,
        scenario1_id: int,
        scenario2_id: int,
        output_path: str
    ) -> str:
        """
        Export scenario comparison to Excel.
        """
        logger.info(f"Exporting comparison: {scenario1_id} vs {scenario2_id}")
        
        from od_matrix_app.repositories.unit_of_work import UnitOfWork
        from od_matrix_app.services.comparison_service import ComparisonService
        
        with UnitOfWork() as uow:
            # Get comparison results
            comparison_service = ComparisonService(uow)
            results = comparison_service.compare_scenarios(scenario1_id, scenario2_id)
            
            # Create workbook
            wb = openpyxl.Workbook()
            ws_default = wb.active
            wb.remove(ws_default)
            
            # Sheet 1: Comparison Summary
            self._create_comparison_summary_sheet(wb, results)
            
            # Sheet 2: Link Impacts
            self._create_link_impacts_sheet(wb, results)
            
            # Save workbook
            wb.save(output_path)
            logger.info(f"✓ Comparison exported: {output_path}")
            
            return output_path

    def _create_comparison_summary_sheet(self, wb, results):
        """Create comparison summary sheet."""
        ws = wb.create_sheet("Perbandingan Skenario")
        
        s1 = results['scenario1']
        s2 = results['scenario2']
        deltas = results['deltas']
        summary = results['summary']
        
        # Title
        ws.merge_cells('A1:E1')
        title_cell = ws['A1']
        title_cell.value = "PERBANDINGAN SKENARIO FORECASTING"
        title_cell.font = Font(size=14, bold=True)
        title_cell.alignment = Alignment(horizontal='center')
        
        # Scenario names
        ws.cell(row=3, column=1, value="Skenario 1 (Do Nothing):").font = Font(bold=True)
        ws.cell(row=3, column=2, value=s1['scenario_name'])
        ws.cell(row=4, column=1, value="Skenario 2 (Do Something):").font = Font(bold=True)
        ws.cell(row=4, column=2, value=s2['scenario_name'])
        
        # Blank row
        ws.row_dimensions[5].height = 5
        
        # Section: Global Metrics
        ws.cell(row=6, column=1, value="PERBANDINGAN METRIK GLOBAL").font = Font(bold=True, size=12)
        
        # Headers
        headers = ['Metrik', 'Skenario 1', 'Skenario 2', 'Delta', 'Delta %']
        for col, header in enumerate(headers, start=1):
            cell = ws.cell(row=7, column=col, value=header)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
            cell.alignment = Alignment(horizontal='center')
        
        # Metrics data
        metrics_data = [
            ('Total Trips', s1['total_trips'], s2['total_trips'], 
             deltas['trips_delta'], deltas['trips_delta_pct']),
            ('Rata-rata V/C', s1['avg_vc'], s2['avg_vc'], 
             deltas['avg_vc_delta'], deltas['avg_vc_delta_pct']),
            ('V/C Maksimum', s1['max_vc'], s2['max_vc'], 
             deltas['max_vc_delta'], deltas['max_vc_delta_pct']),
            ('TSTT (veh-min)', s1['tstt'], s2['tstt'], 
             deltas['tstt_delta'], deltas['tstt_delta_pct']),
            ('Ruas Terkongestsi', s1['congested_links'], s2['congested_links'], 
             deltas['congested_delta'], 0)
        ]
        
        for row_idx, (name, val1, val2, delta, delta_pct) in enumerate(metrics_data, start=8):
            ws.cell(row=row_idx, column=1, value=name)
            
            # Values
            if isinstance(val1, float):
                ws.cell(row=row_idx, column=2, value=round(val1, 2))
                ws.cell(row=row_idx, column=3, value=round(val2, 2))
            else:
                ws.cell(row=row_idx, column=2, value=int(val1))
                ws.cell(row=row_idx, column=3, value=int(val2))
            
            # Delta
            if isinstance(delta, float):
                ws.cell(row=row_idx, column=4, value=round(delta, 2))
            else:
                ws.cell(row=row_idx, column=4, value=int(delta))
            
            # Color code delta
            delta_cell = ws.cell(row=row_idx, column=4)
            if delta > 0:
                delta_cell.font = Font(color="C00000", bold=True)  # Red for increase
            elif delta < 0:
                delta_cell.font = Font(color="00B050", bold=True)  # Green for decrease
            
            # Delta %
            if delta_pct != 0:
                pct_cell = ws.cell(row=row_idx, column=5, value=f"{delta_pct:.1f}%")
                if delta_pct > 0:
                    pct_cell.font = Font(color="C00000")
                else:
                    pct_cell.font = Font(color="00B050")
        
        # Summary section
        last_row = len(metrics_data) + 8
        ws.cell(row=last_row + 2, column=1, value="RINGKASAN DAMPAK").font = Font(bold=True, size=12)
        
        ws.cell(row=last_row + 3, column=1, value="Kenaikan signifikan (>10%):")
        ws.cell(row=last_row + 3, column=2, value=f"{summary['significant_increases']} ruas")
        
        ws.cell(row=last_row + 4, column=1, value="Penurunan signifikan (>10%):")
        ws.cell(row=last_row + 4, column=2, value=f"{summary['significant_decreases']} ruas")
        
        ws.cell(row=last_row + 5, column=1, value="Degradasi LOS:")
        ws.cell(row=last_row + 5, column=2, value=f"{summary['los_degradations']} ruas")
        
        ws.cell(row=last_row + 6, column=1, value="Total ruas dibandingkan:")
        ws.cell(row=last_row + 6, column=2, value=f"{summary['total_links_compared']} ruas")
        
        # Column widths
        ws.column_dimensions['A'].width = 25
        ws.column_dimensions['B'].width = 15
        ws.column_dimensions['C'].width = 15
        ws.column_dimensions['D'].width = 12
        ws.column_dimensions['E'].width = 12
        
        logger.info("Comparison summary sheet created")

    def _create_link_impacts_sheet(self, wb, results):
        """Create link-level impacts sheet."""
        ws = wb.create_sheet("Dampak Per Ruas")
        
        link_comparisons = results['link_comparisons']
        s1_name = results['scenario1']['scenario_name']
        s2_name = results['scenario2']['scenario_name']
        
        # Title
        ws.merge_cells('A1:I1')
        title_cell = ws['A1']
        title_cell.value = "DAMPAK PER RUAS JARINGAN"
        title_cell.font = Font(size=14, bold=True)
        title_cell.alignment = Alignment(horizontal='center')
        
        # Scenario labels
        ws.cell(row=2, column=1, value=f"Skenario 1: {s1_name}").font = Font(italic=True)
        ws.cell(row=3, column=1, value=f"Skenario 2: {s2_name}").font = Font(italic=True)
        
        # Blank row
        ws.row_dimensions[4].height = 5
        
        # Headers
        headers = [
            'ID', 'Nama Ruas', 'Kapasitas',
            f'Volume S1', f'V/C S1', f'LOS S1',
            f'Volume S2', f'V/C S2', f'LOS S2',
            'ΔVolume', 'ΔVolume %', 'ΔV/C', 'LOS Change'
        ]
        
        for col, header in enumerate(headers, start=1):
            cell = ws.cell(row=5, column=col, value=header)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="70AD47", end_color="70AD47", fill_type="solid")
            cell.alignment = Alignment(horizontal='center', wrap_text=True)
        
        # Data rows
        for row_idx, link in enumerate(link_comparisons, start=6):
            ws.cell(row=row_idx, column=1, value=link['link_id'])
            ws.cell(row=row_idx, column=2, value=link['link_name'])
            ws.cell(row=row_idx, column=3, value=round(link['capacity'], 0))
            
            # Scenario 1 data
            ws.cell(row=row_idx, column=4, value=round(link['volume_s1'], 0))
            ws.cell(row=row_idx, column=5, value=round(link['vc_s1'], 3))
            ws.cell(row=row_idx, column=6, value=link['los_s1'])
            
            # Scenario 2 data
            ws.cell(row=row_idx, column=7, value=round(link['volume_s2'], 0))
            ws.cell(row=row_idx, column=8, value=round(link['vc_s2'], 3))
            ws.cell(row=row_idx, column=9, value=link['los_s2'])
            
            # Deltas
            delta_vol = link['volume_delta']
            delta_pct = link['volume_delta_pct']
            delta_vc = link['vc_delta']
            
            # Volume delta
            vol_cell = ws.cell(row=row_idx, column=10, value=round(delta_vol, 0))
            if delta_vol > 0:
                vol_cell.font = Font(color="C00000", bold=True)
            
            # Volume delta %
            pct_cell = ws.cell(row=row_idx, column=11, value=f"{delta_pct:.1f}%")
            if delta_pct > 0:
                pct_cell.font = Font(color="C00000")
            
            # V/C delta
            vc_cell = ws.cell(row=row_idx, column=12, value=round(delta_vc, 3))
            if delta_vc > 0:
                vc_cell.font = Font(color="C00000")
            
            # LOS change
            los_change = link['los_change']
            los_cell = ws.cell(row=row_idx, column=13, value=los_change)
            if "→" in los_change and los_change != "Stable":
                los_cell.font = Font(color="C00000", bold=True)
                los_cell.fill = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
        
        # Column widths
        ws.column_dimensions['A'].width = 6
        ws.column_dimensions['B'].width = 25
        ws.column_dimensions['C'].width = 12
        ws.column_dimensions['D'].width = 12
        ws.column_dimensions['E'].width = 10
        ws.column_dimensions['F'].width = 8
        ws.column_dimensions['G'].width = 12
        ws.column_dimensions['H'].width = 10
        ws.column_dimensions['I'].width = 8
        ws.column_dimensions['J'].width = 12
        ws.column_dimensions['K'].width = 12
        ws.column_dimensions['L'].width = 10
        ws.column_dimensions['M'].width = 12
        
        # Instructions
        last_row = len(link_comparisons) + 6
        ws.cell(row=last_row + 2, column=1, value="KETERANGAN:").font = Font(bold=True)
        ws.cell(row=last_row + 3, column=1, value="• Ruas diurutkan berdasarkan perubahan volume (tertinggi ke terendah)")
        ws.cell(row=last_row + 4, column=1, value="• Warna merah menunjukkan peningkatan (dampak negatif)")
        ws.cell(row=last_row + 5, column=1, value="• Degradasi LOS ditandai dengan highlight kuning")
        
        logger.info(f"Link impacts sheet created with {len(link_comparisons)} links")
