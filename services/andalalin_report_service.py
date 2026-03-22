
from pathlib import Path
from typing import List, Optional
import logging
import numpy as np

from od_matrix_app.repositories.unit_of_work import UnitOfWork
from od_matrix_app.reports.pdf_generator import PDFGenerator
from od_matrix_app.reports.analytics import MatrixAnalytics
from datetime import datetime
from od_matrix_app.reports.chart_utils import ChartGenerator
from od_matrix_app.services.mitigation_service import MitigationService
from od_matrix_app.services.forecast_service import ForecastService

logger = logging.getLogger(__name__)

class AndalalinReportService:
    """
    Service to generate Permenhub 17/2021 compliant Andalalin Reports.
    """
    
    def __init__(self, uow: UnitOfWork):
        self.uow = uow
        
    def generate_report(
        self,
        scenario_id: int,
        output_path: str
    ) -> Path:
        """
        Generate comprehensive PDF report for a specific forecast scenario.
        """
        logger.info(f"Generating Andalalin Report for Scenario {scenario_id} to {output_path}")
        
        with self.uow:
            # 1. Fetch Context Data
            scenario = self.uow.forecast_scenarios.get_by_id(scenario_id)
            if not scenario:
                raise ValueError(f"Scenario {scenario_id} not found")
                
            project = self.uow.projects.get_by_id(scenario.project_id)
            base_matrix_rec = self.uow.od_matrices.get_by_id(scenario.base_matrix_id)
            
            # Forecast Result
            result_rec = self.uow.forecast_results.get_by_scenario(scenario_id)
            if not result_rec:
                raise ValueError("Scenario has no results. Please run forecast first.")
            result_matrix_rec = self.uow.od_matrices.get_by_id(result_rec.forecasted_matrix_id)
            
            # Zones
            zones = self.uow.zones.get_by_project(project.id)
            zones.sort(key=lambda z: z.zone_id)
            zone_names = [f"{z.zone_id}-{z.name}" for z in zones]
            zone_names_clean = [z.name for z in zones] # For analytic tables
            
            # Matrices (numpy)
            base_matrix = np.array(base_matrix_rec.matrix_data)
            forecast_matrix = np.array(result_matrix_rec.matrix_data)
            
            # Growth Factors
            factors = self.uow.growth_factors.get_by_scenario(scenario_id)
            
        # 2. Init Generator
        pdf = PDFGenerator(output_path, f"Andalalin Report - {scenario.name}")
        
        # 3. Build Sections
        
        # --- COVER PAGE ---
        pdf.add_cover_page(
            project_name=project.name,
            location=project.location or "Lokasi Proyek",
            date=datetime.now().strftime("%d %B %Y")
        )
        
        # --- SECTION 1: KONDISI EKSISTING ---
        pdf.add_section_header(1, f"Kondisi Eksisting (Tahun {scenario.base_year})")
        pdf.add_paragraph(
            f"Bab ini menguraikan kondisi pola perjalanan pada tahun dasar ({scenario.base_year}) "
            f"sebagai basis analisis. Data matriks Asal-Tujuan diperoleh dari "
            f"metode {base_matrix_rec.method_used or 'Unknown'}, dengan total pergerakan "
            f"sebesar {base_matrix.sum():,.0f} smp/jam."
        )
        
        pdf.add_subsection_header("1.1 Matriks Asal-Tujuan Tahun Dasar")
        pdf.add_matrix_table(base_matrix, zone_names, f"Tabel 1.1: Matriks OD Tahun {scenario.base_year}")
        pdf.add_heatmap(base_matrix, zone_names, f"Gambar 1.1: Pola Sebaran Perjalanan {scenario.base_year}")
        
        # --- SECTION 2: METODOLOGI ---
        pdf.add_section_header(2, "Metodologi Pembebanan & Forecasting")
        pdf.add_paragraph(
            "Untuk memproyeksikan kebutuhan lalu lintas di masa mendatang, digunakan "
            f"metode {scenario.forecast_method.upper()} (Doubly Constrained Gravity Model / Furness). "
            "Metode ini memastikan keseimbangan antara target bangkitan (production) dan "
            "tarikan (attraction) di setiap zona lalu lintas."
        )
        pdf.add_paragraph(
            f"Tahun target analisis adalah {scenario.target_year}, dengan asumsi pertumbuhan "
            "zona yang spesifik berdasarkan tata guna lahan."
        )
        
        # --- SECTION 3: PROYEKSI LALU LINTAS ---
        pdf.add_section_header(3, f"Proyeksi Lalu Lintas (Tahun {scenario.target_year})")
        
        # 3.1 Growth Factors Table
        pdf.add_subsection_header("3.1 Faktor Pertumbuhan Zona")
        pdf.add_paragraph(
            "Faktor pertumbuhan berikut diterapkan pada setiap zona untuk mencerminkan "
            "peningkatan aktivitas tata guna lahan:"
        )
        
        factor_data = []
        # Create map for fast lookup
        factor_map = {f.zone_id: f for f in factors}
        for z in zones:
            f = factor_map.get(z.id)
            if f:
                p_text = f"{f.production_factor:.2f}"
                a_text = f"{f.attraction_factor:.2f}"
            else:
                p_text = "1.00 (Default)"
                a_text = "1.00 (Default)"
            factor_data.append([str(z.zone_id), z.name, p_text, a_text])
            
        pdf.add_data_table(
            factor_data, 
            ["ID", "Nama Zona", "Faktor Produksi", "Faktor Tarikan"], 
            "Tabel 3.1: Asumsi Pertumbuhan Zona"
        )
        
        # 3.2 Projected Matrix
        pdf.add_subsection_header("3.2 Matriks Hasil Proyeksi")
        growth_metrics = MatrixAnalytics.compare_growth(base_matrix, forecast_matrix, zone_names)
        pdf.add_paragraph(
            f"Hasil pemodelan menunjukkan total perjalanan pada tahun {scenario.target_year} "
            f"mencapai {growth_metrics['forecast_total']:,.0f} smp/jam, mengalami peningkatan "
            f"sebesar {growth_metrics['diff_abs']:,.0f} perjalanan (+{growth_metrics['diff_pct']:.1f}%) "
            f"dibandingkan tahun dasar."
        )
        
        pdf.add_matrix_table(forecast_matrix, zone_names, f"Tabel 3.2: Matriks OD Tahun {scenario.target_year}")
        pdf.add_heatmap(forecast_matrix, zone_names, f"Gambar 3.1: Pola Proyeksi {scenario.target_year}")
        
        # --- SECTION 4: ANALISIS DAMPAK ---
        pdf.add_section_header(4, "Analisis Dampak Lalu Lintas")
        
        # 4.1 Top Producing Zones
        pdf.add_subsection_header("4.1 Zona Bangkitan Tertinggi")
        pdf.add_paragraph("Analisis zona dengan kontribusi bangkitan (produktivitas) perjalanan tertinggi:")
        
        rank_prod = MatrixAnalytics.rank_zones_by_production(forecast_matrix, zone_names_clean)
        pdf.add_data_table(rank_prod, ["Rank", "Zona", "Volume", "Share %"], "Tabel 4.1: Top 5 Zona Bangkitan")
        
        # 4.2 Top Attracting Zones
        pdf.add_subsection_header("4.2 Zona Tarikan Tertinggi")
        pdf.add_paragraph("Analisis zona yang menjadi pusat tarikan perjalanan utama:")
        
        rank_attr = MatrixAnalytics.rank_zones_by_attraction(forecast_matrix, zone_names_clean)
        pdf.add_data_table(rank_attr, ["Rank", "Zona", "Volume", "Share %"], "Tabel 4.2: Top 5 Zona Tarikan")
        
        # 4.3 Key Flows
        pdf.add_subsection_header("4.3 Pergerakan Utama (Major Flows)")
        pdf.add_paragraph("Identifikasi pasangan zona (O-D Pair) dengan volume pergerakan terbesar:")
        
        top_pairs = MatrixAnalytics.find_top_od_pairs(forecast_matrix, zone_names_clean)
        pdf.add_data_table(top_pairs, ["Rank", "Asal", "Tujuan", "Volume", "Share %"], "Tabel 4.3: Top 10 Pergerakan Utama")

        # --- SECTION 6: ANALISIS KINERJA & MITIGASI ---
        self._add_performance_analysis_chapter(
            pdf,
            scenario.project_id,
            scenario_id
        )
        
        # --- SECTION 5: KESIMPULAN ---
        pdf.add_section_header(5, "Kesimpulan")
        
        dominant_flow_text = ""
        if top_pairs:
            dominant_flow_text = f" Peningkatan ini didominasi oleh pergerakan dari zona {top_pairs[0][1]} menuju zona {top_pairs[0][2]}."
            
        pdf.add_paragraph(
            f"Berdasarkan hasil analisis forecasting {scenario.name}, dapat disimpulkan bahwa "
            f"wilayah studi akan mengalami pertumbuhan lalu lintas sebesar {growth_metrics['diff_pct']:.1f}% "
            f"pada tahun {scenario.target_year}.{dominant_flow_text}"
        )
        pdf.add_paragraph(
            "Laporan ini disusun sebagai bagian dari dokumen Analisis Dampak Lalu Lintas (ANDALALIN) "
            "sesuai ketentuan Peraturan Menteri Perhubungan No. 17 Tahun 2021."
        )
        
        return pdf.save()

    def _add_performance_analysis_chapter(
        self,
        pdf_generator,
        project_id: int,
        forecast_scenario_id: int
    ):
        """
        Add Bab 6: Analisis Kinerja Jaringan & Mitigasi.
        
        Includes:
        - V/C distribution histogram
        - Top 10 congested links chart
        - Mitigation suggestions table
        - Cost summary
        """
        logger.info("Adding performance analysis chapter with charts and mitigation")
        
        from od_matrix_app.repositories.unit_of_work import UnitOfWork
        
        with UnitOfWork() as uow:
            forecast_service = ForecastService(uow)
            
            # Run forecast assignment to get link volumes
            assignment_results = forecast_service.run_forecast_assignment(
                project_id=project_id,
                forecast_scenario_id=forecast_scenario_id
            )
            
            link_volumes = assignment_results['link_volumes']
            network_metrics = assignment_results['network_metrics']
            
            # Generate mitigation suggestions
            mitigation_service = MitigationService()
            suggestions = mitigation_service.suggest_improvements(link_volumes)
            mitigation_dict = mitigation_service.export_to_dict(suggestions)
            mitigation_summary = mitigation_service.get_summary_statistics(suggestions)
        
        # Chapter heading
        pdf_generator.add_section_header(6, "Analisis Kinerja Jaringan & Mitigasi")
        
        # Introduction text
        intro_text = f"""
        Analisis kinerja jaringan jalan tahun {assignment_results['forecast_year']} 
        menunjukkan kondisi sebagai berikut:
        
        • Rata-rata V/C: {network_metrics['avg_vc']:.3f}
        • V/C Maksimum: {network_metrics['max_vc']:.3f}
        • Jumlah ruas terkongestsi (V/C > 0.85): {network_metrics['congested_links']} ruas
        
        Berdasarkan analisis ini, diperlukan {mitigation_summary['total_links']} tindakan 
        mitigasi dengan estimasi biaya total Rp {mitigation_summary['total_cost_billions']:.2f} Miliar.
        """
        
        pdf_generator.add_paragraph(intro_text)
        # pdf_generator.add_spacer() # Not available in current PDFGenerator? Use paragraph spacing.
        
        # Create charts
        vc_histogram = ChartGenerator.create_vc_histogram(link_volumes)
        congested_chart = ChartGenerator.create_top_congested_chart(link_volumes, top_n=10)
        
        # Add charts
        pdf_generator.add_charts_section(
            charts=[
                (vc_histogram, "6.1 Distribusi V/C Ratio Jaringan"),
                (congested_chart, "6.2 Ruas dengan V/C Tertinggi")
            ],
            section_title=None  # Already added above
        )
        
        # Mitigation table
        pdf_generator.add_subsection_header("6.3 Rekomendasi Mitigasi")
        
        if mitigation_dict:
            # Create mitigation table
            table_data = []
            
            for i, suggestion in enumerate(mitigation_dict[:15], start=1):  # Limit Top 15 rows for PDF
                table_data.append([
                    str(i),
                    suggestion['link_name'][:25],
                    f"{suggestion['current_vc']:.2f}",
                    suggestion['current_los'],
                    str(suggestion['lanes_to_add']),
                    f"{suggestion['cost_estimate_millions']/1000:.1f} M",
                    suggestion['priority']
                ])
            
            # Add table using existing PDF generator table method
            pdf_generator.add_data_table(
                table_data,
                headers=['No', 'Nama Ruas', 'V/C', 'LOS', '+Lajur', 'Biaya', 'Prio'],
                title="Tabel 6.1: Rekomendasi Mitigasi (Top 15)",
                col_widths=None # Auto
            )
        else:
            pdf_generator.add_paragraph(
                "Tidak ada ruas yang memerlukan mitigasi (semua V/C < 0.85)."
            )
        
        # Summary
        summary_text = f"""
        Ringkasan Rekomendasi Mitigasi:
        
        • Total ruas memerlukan mitigasi: {mitigation_summary['total_links']} ruas
        • Total penambahan lajur: {mitigation_summary['total_lanes']} lajur
        • Estimasi biaya total: Rp {mitigation_summary['total_cost_billions']:.2f} Miliar
        • Prioritas tinggi: {mitigation_summary['high_priority']} ruas
        • Prioritas sedang: {mitigation_summary['medium_priority']} ruas
        • Prioritas rendah: {mitigation_summary['low_priority']} ruas
        """
        
        pdf_generator.add_paragraph(summary_text)
