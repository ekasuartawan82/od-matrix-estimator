"""
Chart Utilities for PDF Reports
Create Matplotlib charts optimized for ReportLab PDF generation
"""
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend for server-side rendering

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.figure import Figure
import numpy as np
from typing import List, Dict, Tuple
import io
from reportlab.lib.units import inch


class ChartGenerator:
    """Generate publication-quality charts for PDF reports."""
    
    # Color scheme (consistent with Excel LOS colors)
    LOS_COLORS = {
        'A': '#00B050',  # Green
        'B': '#92D050',  # Light green
        'C': '#FFFF00',  # Yellow
        'D': '#FFC000',  # Orange
        'E': '#FF0000',  # Red
        'F': '#C00000'   # Dark red
    }
    
    # Professional color palette
    PRIMARY_COLOR = '#366092'    # Deep blue
    SECONDARY_COLOR = '#70AD47'  # Green
    ACCENT_COLOR = '#FFC000'     # Orange
    
    @staticmethod
    def create_vc_histogram(
        link_volumes: List[Dict],
        width_inches: float = 6.5,
        height_inches: float = 4.0
    ) -> Figure:
        """
        Create V/C ratio distribution histogram with LOS zones.
        
        Args:
            link_volumes: List of dicts with 'vc_ratio' and 'los' keys
            width_inches: Figure width in inches
            height_inches: Figure height in inches
            
        Returns:
            Matplotlib Figure object
        """
        # Extract V/C ratios
        vc_ratios = [link['vc_ratio'] for link in link_volumes]
        
        # Create figure
        fig = Figure(figsize=(width_inches, height_inches), dpi=100)
        ax = fig.add_subplot(111)
        
        # Create histogram
        n, bins, patches = ax.hist(
            vc_ratios,
            bins=np.arange(0, max(1.5, max(vc_ratios) + 0.1), 0.1),
            color=ChartGenerator.PRIMARY_COLOR,
            alpha=0.7,
            edgecolor='black',
            linewidth=0.5
        )
        
        # Color bars by LOS
        for i, patch in enumerate(patches):
            bin_center = (bins[i] + bins[i+1]) / 2
            if bin_center < 0.60:
                patch.set_facecolor(ChartGenerator.LOS_COLORS['A'])
            elif bin_center < 0.70:
                patch.set_facecolor(ChartGenerator.LOS_COLORS['B'])
            elif bin_center < 0.80:
                patch.set_facecolor(ChartGenerator.LOS_COLORS['C'])
            elif bin_center < 0.90:
                patch.set_facecolor(ChartGenerator.LOS_COLORS['D'])
            elif bin_center < 1.00:
                patch.set_facecolor(ChartGenerator.LOS_COLORS['E'])
            else:
                patch.set_facecolor(ChartGenerator.LOS_COLORS['F'])
        
        # Add vertical lines for LOS thresholds
        los_thresholds = [0.60, 0.70, 0.80, 0.90, 1.00]
        for threshold in los_thresholds:
            ax.axvline(
                x=threshold,
                color='gray',
                linestyle='--',
                linewidth=1,
                alpha=0.5
            )
        
        # Labels and title
        ax.set_xlabel('V/C Ratio', fontsize=10, fontweight='bold')
        ax.set_ylabel('Jumlah Ruas', fontsize=10, fontweight='bold')
        ax.set_title(
            'Distribusi V/C Ratio Jaringan Jalan',
            fontsize=12,
            fontweight='bold',
            pad=10
        )
        
        # Legend for LOS zones
        legend_patches = [
            mpatches.Patch(color=ChartGenerator.LOS_COLORS['A'], label='LOS A (<0.60)'),
            mpatches.Patch(color=ChartGenerator.LOS_COLORS['B'], label='LOS B (0.60-0.70)'),
            mpatches.Patch(color=ChartGenerator.LOS_COLORS['C'], label='LOS C (0.70-0.80)'),
            mpatches.Patch(color=ChartGenerator.LOS_COLORS['D'], label='LOS D (0.80-0.90)'),
            mpatches.Patch(color=ChartGenerator.LOS_COLORS['E'], label='LOS E (0.90-1.00)'),
            mpatches.Patch(color=ChartGenerator.LOS_COLORS['F'], label='LOS F (>1.00)'),
        ]
        ax.legend(
            handles=legend_patches,
            loc='upper right',
            fontsize=8,
            framealpha=0.9
        )
        
        # Grid
        ax.grid(axis='y', alpha=0.3, linestyle='-', linewidth=0.5)
        ax.set_axisbelow(True)
        
        # Tight layout
        fig.tight_layout()
        
        return fig
    
    @staticmethod
    def create_top_congested_chart(
        link_volumes: List[Dict],
        top_n: int = 10,
        width_inches: float = 6.5,
        height_inches: float = 4.5
    ) -> Figure:
        """
        Create horizontal bar chart of most congested links.
        
        Args:
            link_volumes: List of dicts with 'link_id', 'name', 'vc_ratio', 'los'
            top_n: Number of top links to show
            width_inches: Figure width in inches
            height_inches: Figure height in inches
            
        Returns:
            Matplotlib Figure object
        """
        # Sort by V/C ratio and get top N
        sorted_links = sorted(link_volumes, key=lambda x: x['vc_ratio'], reverse=True)
        top_links = sorted_links[:top_n]
        
        # Reverse for bottom-to-top display
        top_links = list(reversed(top_links))
        
        # Extract data
        link_names = [
            f"{link['name'][:20]}..." if len(link['name']) > 20 else link['name']
            for link in top_links
        ]
        vc_ratios = [link['vc_ratio'] for link in top_links]
        los_values = [link['los'] for link in top_links]
        
        # Create figure
        fig = Figure(figsize=(width_inches, height_inches), dpi=100)
        ax = fig.add_subplot(111)
        
        # Create horizontal bar chart
        y_pos = np.arange(len(link_names))
        bars = ax.barh(
            y_pos,
            vc_ratios,
            height=0.7,
            edgecolor='black',
            linewidth=0.5
        )
        
        # Color bars by LOS
        for bar, los in zip(bars, los_values):
            bar.set_facecolor(ChartGenerator.LOS_COLORS.get(los, '#CCCCCC'))
        
        # Add value labels on bars
        for i, (bar, vc, los) in enumerate(zip(bars, vc_ratios, los_values)):
            width = bar.get_width()
            label_x = width + 0.02 if width < 1.0 else width - 0.02
            ax.text(
                label_x,
                bar.get_y() + bar.get_height() / 2,
                f'{vc:.2f} ({los})',
                ha='left' if width < 1.0 else 'right',
                va='center',
                fontsize=8,
                fontweight='bold',
                color='black' if width < 1.0 else 'white'
            )
        
        # Add threshold line at V/C = 0.85
        ax.axvline(
            x=0.85,
            color='red',
            linestyle='--',
            linewidth=2,
            alpha=0.7,
            label='Threshold (V/C = 0.85)'
        )
        
        # Labels and title
        ax.set_yticks(y_pos)
        ax.set_yticklabels(link_names, fontsize=9)
        ax.set_xlabel('V/C Ratio', fontsize=10, fontweight='bold')
        ax.set_title(
            f'Top {top_n} Ruas dengan V/C Tertinggi',
            fontsize=12,
            fontweight='bold',
            pad=10
        )
        
        # Legend
        ax.legend(loc='lower right', fontsize=9)
        
        # Grid
        ax.grid(axis='x', alpha=0.3, linestyle='-', linewidth=0.5)
        ax.set_axisbelow(True)
        
        # Set x-axis limit
        max_vc = max(vc_ratios)
        ax.set_xlim(0, max(1.2, max_vc * 1.1))
        
        # Tight layout
        fig.tight_layout()
        
        return fig
    
    @staticmethod
    def create_mitigation_priority_chart(
        mitigation_suggestions: List[Dict],
        width_inches: float = 6.5,
        height_inches: float = 4.0
    ) -> Figure:
        """
        Create chart showing mitigation priorities by cost.
        
        Args:
            mitigation_suggestions: List of dicts with 'link_name', 'cost_estimate'
            width_inches: Figure width in inches
            height_inches: Figure height in inches
            
        Returns:
            Matplotlib Figure object
        """
        # Sort by cost (descending)
        sorted_suggestions = sorted(
            mitigation_suggestions,
            key=lambda x: x.get('cost_estimate', 0),
            reverse=True
        )[:10]  # Top 10 most expensive
        
        # Reverse for bottom-to-top
        sorted_suggestions = list(reversed(sorted_suggestions))
        
        # Extract data
        link_names = [
            f"{s['link_name'][:20]}..." if len(s['link_name']) > 20 else s['link_name']
            for s in sorted_suggestions
        ]
        costs = [s['cost_estimate'] / 1_000_000 for s in sorted_suggestions]  # Convert to millions
        
        # Create figure
        fig = Figure(figsize=(width_inches, height_inches), dpi=100)
        ax = fig.add_subplot(111)
        
        # Create horizontal bar chart
        y_pos = np.arange(len(link_names))
        bars = ax.barh(
            y_pos,
            costs,
            height=0.7,
            color=ChartGenerator.ACCENT_COLOR,
            edgecolor='black',
            linewidth=0.5
        )
        
        # Add value labels
        for bar, cost in zip(bars, costs):
            width = bar.get_width()
            ax.text(
                width + (max(costs) * 0.02),
                bar.get_y() + bar.get_height() / 2,
                f'Rp {cost:.1f}M',
                ha='left',
                va='center',
                fontsize=8,
                fontweight='bold'
            )
        
        # Labels and title
        ax.set_yticks(y_pos)
        ax.set_yticklabels(link_names, fontsize=9)
        ax.set_xlabel('Estimasi Biaya (Juta Rupiah)', fontsize=10, fontweight='bold')
        ax.set_title(
            'Prioritas Mitigasi Berdasarkan Biaya',
            fontsize=12,
            fontweight='bold',
            pad=10
        )
        
        # Grid
        ax.grid(axis='x', alpha=0.3, linestyle='-', linewidth=0.5)
        ax.set_axisbelow(True)
        
        # Tight layout
        fig.tight_layout()
        
        return fig
    
    @staticmethod
    def figure_to_reportlab_image(fig: Figure, dpi: int = 100) -> Tuple[io.BytesIO, float, float]:
        """
        Convert Matplotlib figure to ReportLab-compatible image.
        
        Args:
            fig: Matplotlib Figure object
            dpi: Resolution (dots per inch)
            
        Returns:
            Tuple of (BytesIO buffer, width in inches, height in inches)
        """
        # Save figure to BytesIO buffer as PNG
        buf = io.BytesIO()
        fig.savefig(buf, format='png', dpi=dpi, bbox_inches='tight')
        buf.seek(0)
        
        # Get figure size
        width_inches, height_inches = fig.get_size_inches()
        
        # Close figure to free memory
        plt.close(fig)
        
        return buf, width_inches, height_inches
    
    @staticmethod
    def create_scenario_comparison_chart(
        comparison_data: Dict,
        width_inches: float = 6.5,
        height_inches: float = 4.0
    ) -> Figure:
        """
        Create grouped bar chart comparing two scenarios.
        
        Args:
            comparison_data: Dict with 'scenario1', 'scenario2' metrics
            width_inches: Figure width in inches
            height_inches: Figure height in inches
            
        Returns:
            Matplotlib Figure object
        """
        # Extract metrics
        metrics = ['Total Trips', 'Avg V/C', 'Max V/C', 'Congested Links']
        scenario1_values = [
            comparison_data['scenario1']['total_trips'],
            comparison_data['scenario1']['avg_vc'],
            comparison_data['scenario1']['max_vc'],
            comparison_data['scenario1']['congested_links']
        ]
        scenario2_values = [
            comparison_data['scenario2']['total_trips'],
            comparison_data['scenario2']['avg_vc'],
            comparison_data['scenario2']['max_vc'],
            comparison_data['scenario2']['congested_links']
        ]
        
        # Normalize values for visualization (different scales)
        # This is a simplified approach - adjust based on actual ranges
        
        # Create figure
        fig = Figure(figsize=(width_inches, height_inches), dpi=100)
        ax = fig.add_subplot(111)
        
        # Bar positions
        x = np.arange(len(metrics))
        width = 0.35
        
        # Create grouped bars
        bars1 = ax.bar(
            x - width/2,
            scenario1_values,
            width,
            label='Do Nothing',
            color=ChartGenerator.PRIMARY_COLOR,
            edgecolor='black',
            linewidth=0.5
        )
        bars2 = ax.bar(
            x + width/2,
            scenario2_values,
            width,
            label='Do Something',
            color=ChartGenerator.SECONDARY_COLOR,
            edgecolor='black',
            linewidth=0.5
        )
        
        # Labels and title
        ax.set_ylabel('Nilai', fontsize=10, fontweight='bold')
        ax.set_title(
            'Perbandingan Skenario: Do Nothing vs Do Something',
            fontsize=12,
            fontweight='bold',
            pad=10
        )
        ax.set_xticks(x)
        ax.set_xticklabels(metrics, fontsize=9, rotation=15, ha='right')
        ax.legend(fontsize=9)
        
        # Grid
        ax.grid(axis='y', alpha=0.3, linestyle='-', linewidth=0.5)
        ax.set_axisbelow(True)
        
        # Tight layout
        fig.tight_layout()
        
        return fig
