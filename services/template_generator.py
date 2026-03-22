"""
Network Template Generator for OD Matrix Application
Generates Excel template for complete network data input

Usage:
    python generate_network_template.py --output Network_Template.xlsx --example magelang
    python generate_network_template.py --output Network_Template_Empty.xlsx
"""
import argparse
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
import datetime


def create_styles():
    """Define reusable styles for template."""
    return {
        'header': {
            'font': Font(bold=True, color="FFFFFF", size=11),
            'fill': PatternFill(start_color="366092", end_color="366092", fill_type="solid"),
            'alignment': Alignment(horizontal='center', vertical='center', wrap_text=True),
            'border': Border(
                left=Side(style='thin'),
                right=Side(style='thin'),
                top=Side(style='thin'),
                bottom=Side(style='thin')
            )
        },
        'title': {
            'font': Font(bold=True, size=14),
            'alignment': Alignment(horizontal='center', vertical='center')
        },
        'instruction': {
            'font': Font(size=10),
            'alignment': Alignment(horizontal='left', vertical='top', wrap_text=True)
        },
        'required': {
            'fill': PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")
        },
        'example': {
            'fill': PatternFill(start_color="E7F0FF", end_color="E7F0FF", fill_type="solid")
        }
    }


def create_instructions_sheet(wb, styles):
    """Create comprehensive instructions sheet."""
    ws = wb.active
    ws.title = "INSTRUCTIONS"
    
    # Title
    ws.merge_cells('A1:F1')
    ws['A1'] = "NETWORK DATA TEMPLATE - PANDUAN PENGGUNAAN"
    ws['A1'].font = styles['title']['font']
    ws['A1'].alignment = styles['title']['alignment']
    
    # Version info
    ws['A2'] = f"Version: 1.0 | Generated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}"
    ws['A2'].font = Font(italic=True, size=9)
    
    # Instructions
    instructions = [
        ("", ""),
        ("OVERVIEW", ""),
        ("Template ini digunakan untuk input data jaringan jalan secara terstruktur.", ""),
        ("Template terdiri dari 6 sheets yang harus diisi sesuai urutan:", ""),
        ("", ""),
        ("SHEETS", ""),
        ("1. NODES", "Definisi node/simpang (intersection points)"),
        ("", "   - ID: Unique identifier (integer, mulai dari 1)"),
        ("", "   - X, Y: Koordinat geografis (decimal degrees, WGS84)"),
        ("", "   - Name: Nama node (opsional)"),
        ("", "   - Type: intersection, centroid, atau external"),
        ("", ""),
        ("2. LINKS", "Definisi ruas jalan (network segments)"),
        ("", "   - ID: Unique identifier (integer, mulai dari 1)"),
        ("", "   - From_Node, To_Node: Node ID awal dan akhir"),
        ("", "   - Length_km: Panjang ruas dalam kilometer"),
        ("", "   - Lanes: Jumlah lajur (2, 4, 6, dst)"),
        ("", "   - Width_m: Lebar jalan dalam meter"),
        ("", "   - Road_Type: Arterial, Collector, atau Local"),
        ("", "   - Capacity: Kapasitas (veh/hour) - AUTO-CALCULATED"),
        ("", "   - Name: Nama ruas jalan"),
        ("", ""),
        ("3. ZONES", "Definisi zona lalu lintas (traffic analysis zones)"),
        ("", "   - ID: Unique identifier (integer, mulai dari 1)"),
        ("", "   - Name: Nama zona"),
        ("", "   - Centroid_Node: Node ID yang menjadi pusat zona"),
        ("", "   - X, Y: Koordinat centroid (untuk visualisasi)"),
        ("", ""),
        ("4. CENTROID_CONNECTORS", "Koneksi zona ke jaringan (CRITICAL!)"),
        ("", "   - ID: Unique identifier"),
        ("", "   - Zone_ID: ID zona yang dikoneksikan"),
        ("", "   - Node_ID: ID node jaringan (entry/exit point)"),
        ("", "   - Length_km: Panjang koneksi (biasanya 0.1-0.5 km)"),
        ("", "   - Capacity: Kapasitas (gunakan 9999 untuk unlimited)"),
        ("", "   - Direction: 'in', 'out', atau 'both'"),
        ("", ""),
        ("5. TRAFFIC_COUNTS", "Data volume lalu lintas hasil survei"),
        ("", "   - ID: Unique identifier"),
        ("", "   - Link_ID: ID ruas yang disurvei"),
        ("", "   - Volume: Volume kendaraan (veh/hour)"),
        ("", "   - Direction: AB (from→to) atau BA (to→from)"),
        ("", "   - Date: Tanggal survei (YYYYMMDD)"),
        ("", "   - Time_Period: Jam survei (misal: 07:00-08:00)"),
        ("", ""),
        ("6. MKJI_LOOKUP", "Tabel referensi kapasitas (JANGAN EDIT!)"),
        ("", "   - Reference data untuk auto-calculation capacity"),
        ("", ""),
        ("IMPORTANT NOTES", ""),
        ("⚠️ CRITICAL:", "Setiap zona HARUS memiliki minimal 1 centroid connector!"),
        ("⚠️ CRITICAL:", "Semua link HARUS memiliki capacity > 0!"),
        ("⚠️ VALIDATION:", "Gunakan Data > Data Validation untuk dropdown values"),
        ("💡 TIP:", "Gunakan Magelang example sebagai reference"),
        ("💡 TIP:", "Node ID harus exist sebelum digunakan di Links/Connectors"),
        ("", ""),
        ("COORDINATE SYSTEM", ""),
        ("System:", "WGS84 (EPSG:4326)"),
        ("Format:", "Decimal degrees (contoh: 110.3695, -7.7956)"),
        ("", ""),
        ("UNITS", ""),
        ("Length:", "Kilometers (km)"),
        ("Volume:", "Vehicles per hour (veh/h)"),
        ("Capacity:", "Vehicles per hour (veh/h) - Calculated by App using PKJI 2023 if 0"),
        ("Width:", "Meters (m)"),
        ("", ""),
        ("PKJI 2023 REFERENCE", ""),
        ("Base Capacity:", "4/2-T, 6/2-T, One-Way = 1700 smp/jam/lajur"),
        ("", "2/2-TT = 2800 smp/jam/2-arah"),
        ("", ""),
        ("INPUT PARAMETERS", "Required for PKJI Capacity Calculation"),
        ("Friction Class:", "SR (Sangat Rendah), R (Rendah), S (Sedang), T (Tinggi), ST (Sangat Tinggi)"),
        ("City Size:", "Population in millions (e.g. 0.5, 2.5)"),
        ("", ""),
        ("FRICTION CLASS GUIDE", "Lihat Tab 'PKJI_LOOKUP' untuk detail kriteria"),
        ("SR (<100 events):", "Permukiman, frontage road"),
        ("R (100-299):", "Permukiman, angkot sedikit"),
        ("S (300-499):", "Industri, toko sisi jalan"),
        ("T (500-899):", "Komersial, aktivitas tinggi"),
        ("ST (>900):", "Pasar sisi jalan"),
        ("", ""),
        ("VALIDATION CHECKLIST", ""),
        ("□", "Semua Node ID unik dan berurutan"),
        ("□", "Semua Link memiliki From_Node dan To_Node yang valid"),
        ("□", "Tentukan Friction Class dan City Size untuk akurasi"),
        ("□", "Setiap Zone memiliki ≥1 Centroid Connector"),
        ("□", "Traffic Counts Link_ID sesuai dengan Links.ID"),
        ("□", "Koordinat X, Y dalam range yang reasonable"),
        ("", ""),
        ("SUPPORT", ""),
        ("Documentation:", "See project README.md"),
        ("Issues:", "Contact: [your-email]"),
        ("Version:", "Template v2.0 - PKJI 2023 Compliant"),
    ]
    
    row = 4
    for col1, col2 in instructions:
        ws[f'A{row}'] = col1
        ws[f'B{row}'] = col2
        
        if col1 in ["OVERVIEW", "SHEETS", "IMPORTANT NOTES", "COORDINATE SYSTEM", 
                    "UNITS", "MKJI 2014 REFERENCE", "VALIDATION CHECKLIST", "SUPPORT"]:
            ws[f'A{row}'].font = Font(bold=True, size=11, color="1F4E78")
        elif col1.startswith("⚠️"):
            ws[f'A{row}'].font = Font(bold=True, color="C00000")
        elif col1.startswith("💡"):
            ws[f'A{row}'].font = Font(bold=True, color="00B050")
        
        row += 1
    
    # Column widths
    ws.column_dimensions['A'].width = 25
    ws.column_dimensions['B'].width = 70
    
    return ws


def create_nodes_sheet(wb, styles, example_data=None):
    """Create Nodes sheet with validation."""
    ws = wb.create_sheet("1_NODES")
    
    # Title
    ws.merge_cells('A1:E1')
    ws['A1'] = "NETWORK NODES (SIMPANG / INTERSECTION POINTS)"
    ws['A1'].font = styles['title']['font']
    ws['A1'].alignment = styles['title']['alignment']
    
    # Headers
    headers = ['ID', 'X', 'Y', 'Name', 'Type']
    for col_idx, header in enumerate(headers, start=1):
        cell = ws.cell(row=3, column=col_idx, value=header)
        cell.font = styles['header']['font']
        cell.fill = styles['header']['fill']
        cell.alignment = styles['header']['alignment']
        cell.border = styles['header']['border']
    
    # Data validation for Type
    type_validation = DataValidation(
        type="list",
        formula1='"intersection,centroid,external"',
        allow_blank=False
    )
    type_validation.error = 'Invalid node type'
    type_validation.errorTitle = 'Invalid Entry'
    ws.add_data_validation(type_validation)
    type_validation.add(f'E4:E1000')
    
    # Example data if provided
    if example_data:
        for row_idx, node in enumerate(example_data, start=4):
            ws.cell(row=row_idx, column=1, value=node['id'])
            ws.cell(row=row_idx, column=2, value=node['x'])
            ws.cell(row=row_idx, column=3, value=node['y'])
            ws.cell(row=row_idx, column=4, value=node.get('name', f"Node {node['id']}"))
            ws.cell(row=row_idx, column=5, value=node.get('type', 'intersection'))
    else:
        # Add one example row
        ws['A4'] = 1
        ws['B4'] = 110.3695
        ws['C4'] = -7.7956
        ws['D4'] = "Node 1"
        ws['E4'] = "intersection"
        
        for col in ['A', 'B', 'C', 'D', 'E']:
            ws[f'{col}4'].fill = styles['example']['fill']
    
    # Column widths
    ws.column_dimensions['A'].width = 8
    ws.column_dimensions['B'].width = 12
    ws.column_dimensions['C'].width = 12
    ws.column_dimensions['D'].width = 25
    ws.column_dimensions['E'].width = 15
    
    return ws


def create_links_sheet(wb, styles, example_data=None):
    """Create Links sheet with capacity formula."""
    ws = wb.create_sheet("2_LINKS")
    
    # Title
    ws.merge_cells('A1:I1')
    ws['A1'] = "NETWORK LINKS (RUAS JALAN / ROAD SEGMENTS)"
    ws['A1'].font = styles['title']['font']
    ws['A1'].alignment = styles['title']['alignment']
    
    # Headers
    headers = ['ID', 'From_Node', 'To_Node', 'Length_km', 'Lanes', 
               'Width_m', 'Road_Type', 'Friction_Class', 'City_Size_Pop', 
               'Free_Flow_Speed', 'Capacity', 'Name']
    for col_idx, header in enumerate(headers, start=1):
        cell = ws.cell(row=3, column=col_idx, value=header)
        cell.font = styles['header']['font']
        cell.fill = styles['header']['fill']
        cell.alignment = styles['header']['alignment']
        cell.border = styles['header']['border']
    
    # Data validation for Road_Type
    type_validation = DataValidation(
        type="list",
        formula1='"2/2-TT,4/2-T,6/2-T,One-Way"',
        allow_blank=False
    )
    ws.add_data_validation(type_validation)
    type_validation.add('G4:G1000')
    
    # Data validation for Friction_Class
    friction_validation = DataValidation(
        type="list",
        formula1='"SR,R,S,T,ST"',
        allow_blank=True
    )
    ws.add_data_validation(friction_validation)
    friction_validation.add('H4:H1000')
    
    # Example data if provided
    if example_data:
        for row_idx, link in enumerate(example_data, start=4):
            ws.cell(row=row_idx, column=1, value=link['id'])
            ws.cell(row=row_idx, column=2, value=link['from_node'])
            ws.cell(row=row_idx, column=3, value=link['to_node'])
            ws.cell(row=row_idx, column=4, value=link['length'])
            ws.cell(row=row_idx, column=5, value=link['lanes'])
            ws.cell(row=row_idx, column=6, value=link.get('width', link['lanes'] * 3.5))
            ws.cell(row=row_idx, column=7, value=link.get('road_type', 'Arterial'))
            ws.cell(row=row_idx, column=8, value=link.get('friction_class', 'S'))
            ws.cell(row=row_idx, column=9, value=link.get('city_size', 1.0))
            
            # Speed (Default 40 if not provided)
            ws.cell(row=row_idx, column=10, value=link.get('speed', 40))
            
            # Capacity provided or leave 0 for auto-calc
            capacity = link.get('capacity', 0)
            ws.cell(row=row_idx, column=11, value=capacity)
            
            ws.cell(row=row_idx, column=12, value=link.get('name', f"Link {link['id']}"))
    else:
        # Add example row with formula
        ws['A4'] = 1
        ws['B4'] = 1
        ws['C4'] = 2
        ws['D4'] = 1.5
        ws['E4'] = 2
        ws['F4'] = 7.0
        ws['G4'] = "2/2-TT"
        ws['H4'] = "S"
        ws['I4'] = 0.5
        # Speed
        ws['J4'] = 40
        # Capacity
        ws['K4'] = 0 
        ws['L4'] = "Jl. Contoh"
        
        for col in ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L']:
            ws[f'{col}4'].fill = styles['example']['fill']
    
    # Column widths
    ws.column_dimensions['A'].width = 8
    ws.column_dimensions['B'].width = 10
    ws.column_dimensions['C'].width = 10
    ws.column_dimensions['D'].width = 12
    ws.column_dimensions['E'].width = 8
    ws.column_dimensions['F'].width = 10
    ws.column_dimensions['G'].width = 12
    ws.column_dimensions['H'].width = 15 # Friction
    ws.column_dimensions['I'].width = 15 # City Size
    ws.column_dimensions['J'].width = 12 # Speed
    ws.column_dimensions['K'].width = 12 # Capacity
    ws.column_dimensions['L'].width = 25 # Name
    
    return ws


def create_zones_sheet(wb, styles, example_data=None):
    """Create Zones sheet."""
    ws = wb.create_sheet("3_ZONES")
    
    # Title
    ws.merge_cells('A1:E1')
    ws['A1'] = "TRAFFIC ANALYSIS ZONES (TAZ)"
    ws['A1'].font = styles['title']['font']
    ws['A1'].alignment = styles['title']['alignment']
    
    # Headers
    headers = ['ID', 'Name', 'Centroid_Node', 'X', 'Y']
    for col_idx, header in enumerate(headers, start=1):
        cell = ws.cell(row=3, column=col_idx, value=header)
        cell.font = styles['header']['font']
        cell.fill = styles['header']['fill']
        cell.alignment = styles['header']['alignment']
        cell.border = styles['header']['border']
    
    # Example data if provided
    if example_data:
        for row_idx, zone in enumerate(example_data, start=4):
            ws.cell(row=row_idx, column=1, value=zone['id'])
            ws.cell(row=row_idx, column=2, value=zone['name'])
            ws.cell(row=row_idx, column=3, value=zone['centroid_node'])
            ws.cell(row=row_idx, column=4, value=zone['x'])
            ws.cell(row=row_idx, column=5, value=zone['y'])
    else:
        # Example row
        ws['A4'] = 1
        ws['B4'] = "Pusat Kota"
        ws['C4'] = 28
        ws['D4'] = 110.40
        ws['E4'] = -7.80
        
        for col in ['A', 'B', 'C', 'D', 'E']:
            ws[f'{col}4'].fill = styles['example']['fill']
    
    # Column widths
    ws.column_dimensions['A'].width = 8
    ws.column_dimensions['B'].width = 30
    ws.column_dimensions['C'].width = 15
    ws.column_dimensions['D'].width = 12
    ws.column_dimensions['E'].width = 12
    
    return ws


def create_centroid_connectors_sheet(wb, styles, example_data=None):
    """Create Centroid Connectors sheet (CRITICAL!)."""
    ws = wb.create_sheet("4_CENTROID_CONNECTORS")
    
    # Title
    ws.merge_cells('A1:F1')
    ws['A1'] = "CENTROID CONNECTORS (KONEKSI ZONA KE JARINGAN) ⚠️ CRITICAL!"
    ws['A1'].font = Font(bold=True, size=14, color="C00000")
    ws['A1'].alignment = styles['title']['alignment']
    
    # Warning
    ws.merge_cells('A2:F2')
    ws['A2'] = "⚠️ SETIAP ZONA HARUS MEMILIKI MINIMAL 1 CONNECTOR! Tanpa ini, MaxEnt tidak akan konvergen!"
    ws['A2'].font = Font(bold=True, color="C00000")
    ws['A2'].alignment = Alignment(horizontal='center')
    ws['A2'].fill = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
    
    # Headers
    headers = ['ID', 'Zone_ID', 'Node_ID', 'Length_km', 'Capacity', 'Direction']
    for col_idx, header in enumerate(headers, start=1):
        cell = ws.cell(row=4, column=col_idx, value=header)
        cell.font = styles['header']['font']
        cell.fill = styles['header']['fill']
        cell.alignment = styles['header']['alignment']
        cell.border = styles['header']['border']
    
    # Data validation for Direction
    dir_validation = DataValidation(
        type="list",
        formula1='"in,out,both"',
        allow_blank=False
    )
    ws.add_data_validation(dir_validation)
    dir_validation.add('F5:F1000')
    
    # Example data if provided
    if example_data:
        for row_idx, conn in enumerate(example_data, start=5):
            ws.cell(row=row_idx, column=1, value=conn['id'])
            ws.cell(row=row_idx, column=2, value=conn['zone_id'])
            ws.cell(row=row_idx, column=3, value=conn['node_id'])
            ws.cell(row=row_idx, column=4, value=conn.get('length', 0.5))
            ws.cell(row=row_idx, column=5, value=conn.get('capacity', 9999))
            ws.cell(row=row_idx, column=6, value=conn.get('direction', 'both'))
    else:
        # Example rows (one per zone minimum)
        ws['A5'] = 91
        ws['B5'] = 1
        ws['C5'] = 28
        ws['D5'] = 0.5
        ws['E5'] = 9999
        ws['F5'] = "both"
        
        for col in ['A', 'B', 'C', 'D', 'E', 'F']:
            ws[f'{col}5'].fill = styles['example']['fill']
    
    # Column widths
    ws.column_dimensions['A'].width = 8
    ws.column_dimensions['B'].width = 10
    ws.column_dimensions['C'].width = 10
    ws.column_dimensions['D'].width = 12
    ws.column_dimensions['E'].width = 12
    ws.column_dimensions['F'].width = 12
    
    return ws


def create_traffic_counts_sheet(wb, styles, example_data=None):
    """Create Traffic Counts sheet."""
    ws = wb.create_sheet("5_TRAFFIC_COUNTS")
    
    # Title
    ws.merge_cells('A1:F1')
    ws['A1'] = "TRAFFIC COUNTS (DATA SURVEI LALU LINTAS)"
    ws['A1'].font = styles['title']['font']
    ws['A1'].alignment = styles['title']['alignment']
    
    # Headers (Matched to format_counts.xlsx)
    headers = ['count_id', 'link_id', 'link_name', 'observed_volume', 'count_date', 'time_period', 'reliability', 'direction']
    for col_idx, header in enumerate(headers, start=1):
        cell = ws.cell(row=3, column=col_idx, value=header)
        cell.font = styles['header']['font']
        cell.fill = styles['header']['fill']
        cell.alignment = styles['header']['alignment']
        cell.border = styles['header']['border']
    
    # Data validation for Direction
    dir_validation = DataValidation(
        type="list",
        formula1='"AB,BA,Bidirectional"',
        allow_blank=True
    )
    ws.add_data_validation(dir_validation)
    dir_validation.add('H4:H1000')
    
    # Example data if provided
    if example_data:
        for row_idx, count in enumerate(example_data, start=4):
            ws.cell(row=row_idx, column=1, value=count['id'])
            ws.cell(row=row_idx, column=2, value=count['link_id'])
            ws.cell(row=row_idx, column=3, value=f"Link {count['link_id']}") # Link Name
            ws.cell(row=row_idx, column=4, value=count['volume'])
            ws.cell(row=row_idx, column=5, value=count.get('date', '2024-12-01'))
            ws.cell(row=row_idx, column=6, value=count.get('time_period', 'AM Peak'))
            ws.cell(row=row_idx, column=7, value='high') # Reliability
            ws.cell(row=row_idx, column=8, value=count.get('direction', 'AB'))
    else:
        # Example row
        ws['A4'] = 1
        ws['B4'] = 1
        ws['C4'] = "Jl. Contoh"
        ws['D4'] = 1250
        ws['E4'] = "2024-12-01"
        ws['F4'] = "AM Peak"
        ws['G4'] = "high"
        ws['H4'] = "AB"
        
        for col in ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']:
            ws[f'{col}4'].fill = styles['example']['fill']
    
    # Column widths
    ws.column_dimensions['A'].width = 8  # count_id
    ws.column_dimensions['B'].width = 10 # link_id
    ws.column_dimensions['C'].width = 20 # link_name
    ws.column_dimensions['D'].width = 15 # observed_volume
    ws.column_dimensions['E'].width = 15 # date
    ws.column_dimensions['F'].width = 15 # time
    ws.column_dimensions['G'].width = 12 # reliability
    ws.column_dimensions['H'].width = 12 # direction
    
    return ws


def create_pkji_lookup_sheet(wb, styles):
    """Create PKJI 2023 capacity lookup table for reference."""
    ws = wb.create_sheet("PKJI_LOOKUP")
    
    # Title
    ws.merge_cells('A1:E1')
    ws['A1'] = "PKJI 2023 REFERENCE TABLES (DO NOT EDIT!)"
    ws['A1'].font = Font(bold=True, size=12, color="C00000")
    ws['A1'].alignment = styles['title']['alignment']
    
    # 1. Base Capacity Table
    ws['A3'] = "TABLE 4-1: BASE CAPACITY (C0)"
    ws['A3'].font = Font(bold=True)
    
    headers = ['Tipe Jalan', 'Kapasitas Dasar (smp/jam)', 'Catatan']
    for col_idx, header in enumerate(headers, start=1):
        cell = ws.cell(row=4, column=col_idx, value=header)
        cell.font = styles['header']['font']
        cell.fill = styles['header']['fill']
    
    pkji_c0 = [
        ('4/2-T, 6/2-T, 8/2-T', 1700, 'Per Lane (One Way)'),
        ('Jalan Satu Arah', 1700, 'Per Lane'),
        ('2/2-TT', 2800, 'Total Two Directions'),
    ]
    
    row = 5
    for item in pkji_c0:
        ws.cell(row=row, column=1, value=item[0])
        ws.cell(row=row, column=2, value=item[1])
        ws.cell(row=row, column=3, value=item[2])
        row += 1

    row += 2
    
    # 2. Friction Class Table
    ws[f'A{row}'] = "TABLE 4-9: SIDE FRICTION CLASS (KHS)"
    ws[f'A{row}'].font = Font(bold=True)
    row += 1
    
    headers_f = ['Kelas', 'Events/Hour', 'Deskripsi']
    for col_idx, header in enumerate(headers_f, start=1):
        cell = ws.cell(row=row, column=col_idx, value=header)
        cell.font = styles['header']['font']
        cell.fill = styles['header']['fill']
    
    row += 1
    friction_data = [
        ('SR (Sangat Rendah)', '< 100', 'Permukiman, frontage road'),
        ('R (Rendah)', '100 - 299', 'Permukiman, angkot sedikit'),
        ('S (Sedang)', '300 - 499', 'Industri, toko sisi jalan'),
        ('T (Tinggi)', '500 - 899', 'Komersial, aktivitas tinggi'),
        ('ST (Sangat Tinggi)', '> 900', 'Komersial, pasar sisi jalan'),
    ]
    
    for item in friction_data:
        ws.cell(row=row, column=1, value=item[0])
        ws.cell(row=row, column=2, value=item[1])
        ws.cell(row=row, column=3, value=item[2])
        row += 1
        
    row += 2
    
    # 3. City Size Table
    ws[f'A{row}'] = "TABLE 4-7: CITY SIZE FACTOR (FCUK)"
    ws[f'A{row}'].font = Font(bold=True)
    row += 1
    
    headers_c = ['Ukuran Kota (Juta Jiwa)', 'Kelas', 'FCUK']
    for col_idx, header in enumerate(headers_c, start=1):
        cell = ws.cell(row=row, column=col_idx, value=header)
        cell.font = styles['header']['font']
        cell.fill = styles['header']['fill']
    
    row += 1
    city_size_data = [
        ('< 0.1', 'Sangat Kecil', 0.86),
        ('0.1 - 0.5', 'Kecil', 0.90),
        ('0.5 - 1.0', 'Sedang', 0.94),
        ('1.0 - 3.0', 'Besar', 1.00),
        ('> 3.0', 'Sangat Besar', 1.04),
    ]
    
    for item in city_size_data:
        ws.cell(row=row, column=1, value=item[0])
        ws.cell(row=row, column=2, value=item[1])
        ws.cell(row=row, column=3, value=item[2])
        row += 1
    
    # Column widths
    ws.column_dimensions['A'].width = 25
    ws.column_dimensions['B'].width = 20
    ws.column_dimensions['C'].width = 30
    
    return ws


def get_magelang_example_data():
    """Get Magelang project data as example (simplified)."""
    
    # Simplified Magelang network (subset for template)
    nodes = [
        {'id': 28, 'x': 110.2175, 'y': -7.4803, 'name': 'Zone 1 Centroid', 'type': 'centroid'},
        {'id': 29, 'x': 110.2089, 'y': -7.4650, 'name': 'Zone 2 Centroid', 'type': 'centroid'},
        {'id': 30, 'x': 110.2361, 'y': -7.4722, 'name': 'Zone 3 Centroid', 'type': 'centroid'},
        {'id': 31, 'x': 110.2200, 'y': -7.4986, 'name': 'Zone 4 Centroid', 'type': 'centroid'},
        {'id': 32, 'x': 110.1978, 'y': -7.4792, 'name': 'Zone 5 Centroid', 'type': 'centroid'},
        {'id': 33, 'x': 110.2261, 'y': -7.4653, 'name': 'Zone 6 Centroid', 'type': 'centroid'},
        {'id': 34, 'x': 110.2067, 'y': -7.4989, 'name': 'Zone 7 Centroid', 'type': 'centroid'},
        {'id': 1, 'x': 110.2178, 'y': -7.4825, 'name': 'Intersection 1', 'type': 'intersection'},
        {'id': 2, 'x': 110.2192, 'y': -7.4811, 'name': 'Intersection 2', 'type': 'intersection'},
        {'id': 3, 'x': 110.2206, 'y': -7.4797, 'name': 'Intersection 3', 'type': 'intersection'},
    ]
    
    links = [
        {'id': 1, 'from_node': 28, 'to_node': 1, 'length': 0.25, 'lanes': 2, 'width': 7.0, 
         'road_type': '2/2-TT', 'friction_class': 'S', 'city_size': 0.12,
         'capacity': 0, 'name': 'Jl. Veteran (Pusat)'},
        {'id': 2, 'from_node': 1, 'to_node': 2, 'length': 0.18, 'lanes': 4, 'width': 14.0, 
         'road_type': '4/2-T', 'friction_class': 'S', 'city_size': 0.12,
         'capacity': 0, 'name': 'Jl. Ahmad Yani'},
        {'id': 3, 'from_node': 2, 'to_node': 3, 'length': 0.22, 'lanes': 2, 'width': 7.0, 
         'road_type': '2/2-TT', 'friction_class': 'R', 'city_size': 0.12,
         'capacity': 0, 'name': 'Jl. Pemuda'},
    ]
    
    zones = [
        {'id': 1, 'name': 'Pusat Kota', 'centroid_node': 28, 'x': 110.2175, 'y': -7.4803},
        {'id': 2, 'name': 'Utara (Eksternal)', 'centroid_node': 29, 'x': 110.2089, 'y': -7.4650},
        {'id': 3, 'name': 'Timur (Eksternal)', 'centroid_node': 30, 'x': 110.2361, 'y': -7.4722},
        {'id': 4, 'name': 'Selatan (Eksternal)', 'centroid_node': 31, 'x': 110.2200, 'y': -7.4986},
        {'id': 5, 'name': 'Barat (Eksternal)', 'centroid_node': 32, 'x': 110.1978, 'y': -7.4792},
        {'id': 6, 'name': 'Kawasan Komersial', 'centroid_node': 33, 'x': 110.2261, 'y': -7.4653},
        {'id': 7, 'name': 'Kawasan Residensial', 'centroid_node': 34, 'x': 110.2067, 'y': -7.4989},
    ]
    
    centroid_connectors = [
        {'id': 91, 'zone_id': 1, 'node_id': 1, 'length': 0.25, 'capacity': 9999, 'direction': 'both'},
        {'id': 92, 'zone_id': 2, 'node_id': 2, 'length': 0.30, 'capacity': 9999, 'direction': 'both'},
        {'id': 93, 'zone_id': 3, 'node_id': 3, 'length': 0.20, 'capacity': 9999, 'direction': 'both'},
        # Add connectors for remaining zones to satisfy validation
        {'id': 94, 'zone_id': 4, 'node_id': 1, 'length': 0.5, 'capacity': 9999, 'direction': 'both'},
        {'id': 95, 'zone_id': 5, 'node_id': 2, 'length': 0.5, 'capacity': 9999, 'direction': 'both'},
        {'id': 96, 'zone_id': 6, 'node_id': 3, 'length': 0.5, 'capacity': 9999, 'direction': 'both'},
        {'id': 97, 'zone_id': 7, 'node_id': 1, 'length': 0.5, 'capacity': 9999, 'direction': 'both'},
    ]
    
    traffic_counts = [
        {'id': 1, 'link_id': 1, 'volume': 1250, 'direction': 'AB', 'date': '20241015', 'time_period': '07:00-08:00'},
        {'id': 2, 'link_id': 2, 'volume': 2340, 'direction': 'AB', 'date': '20241015', 'time_period': '07:00-08:00'},
        {'id': 3, 'link_id': 3, 'volume': 1850, 'direction': 'AB', 'date': '20241015', 'time_period': '07:00-08:00'},
    ]
    
    return {
        'nodes': nodes,
        'links': links,
        'zones': zones,
        'centroid_connectors': centroid_connectors,
        'traffic_counts': traffic_counts
    }


def create_distance_matrix_sheet(wb, styles, example_zones=None):
    """Create Distance Matrix sheet."""
    ws = wb.create_sheet("6_DISTANCE_MATRIX")
    
    # Title
    ws.merge_cells('A1:E1')
    ws['A1'] = "DISTANCE MATRIX (KM)"
    ws['A1'].font = styles['title']['font']
    ws['A1'].alignment = styles['title']['alignment']
    
    # Instruction
    ws['A2'] = "Format: Zone IDs as Row and Column Headers. Values in km."
    ws['A2'].font = Font(italic=True)
    
    # Headers
    # If example data, use their IDs. Else use 1..5 placeholder
    zone_ids = [z['id'] for z in example_zones] if example_zones else [1, 2, 3, 4, 5]
    
    # Column Headers (Row 3)
    # Start from B3 (A3 is corner)
    ws['A3'] = "O/D"
    ws['A3'].font = styles['header']['font']
    ws['A3'].fill = styles['header']['fill']
    ws['A3'].alignment = styles['header']['alignment']
    
    for idx, z_id in enumerate(zone_ids, start=2): # Col B=2
        cell = ws.cell(row=3, column=idx, value=z_id)
        cell.font = styles['header']['font']
        cell.fill = styles['header']['fill']
        cell.alignment = styles['header']['alignment']
        cell.border = styles['header']['border']
    
    # Row Headers and Data (Start Row 4)
    for r_idx, z_id_row in enumerate(zone_ids, start=4):
        # Row Header
        header_cell = ws.cell(row=r_idx, column=1, value=z_id_row)
        header_cell.font = styles['header']['font']
        header_cell.fill = styles['header']['fill']
        header_cell.alignment = styles['header']['alignment']
        header_cell.border = styles['header']['border']
        
        # Identity diagonal
        diag_col = r_idx - 2 
        ws.cell(row=r_idx, column=diag_col, value=0)
        
        # If no example data, maybe fill with dummy? 
        # Leave empty is better, except diagonal.
    
    # Column widths
    ws.column_dimensions['A'].width = 8
    for i in range(2, len(zone_ids) + 3):
        col_letter = openpyxl.utils.get_column_letter(i)
        ws.column_dimensions[col_letter].width = 8
        
    return ws


def generate_template(output_path: str, include_example: bool = False):
    """
    Generate network template Excel file.
    
    Args:
        output_path: Path to save template
        include_example: If True, include Magelang example data
    """
    print(f"Generating network template: {output_path}")
    print(f"Include example data: {include_example}")
    
    # Create workbook
    wb = openpyxl.Workbook()
    styles = create_styles()
    
    # Get example data if requested
    example_data = get_magelang_example_data() if include_example else None
    
    # Create all sheets
    print("Creating INSTRUCTIONS sheet...")
    create_instructions_sheet(wb, styles)
    
    print("Creating NODES sheet...")
    create_nodes_sheet(wb, styles, example_data['nodes'] if example_data else None)
    
    print("Creating LINKS sheet...")
    create_links_sheet(wb, styles, example_data['links'] if example_data else None)
    
    print("Creating ZONES sheet...")
    create_zones_sheet(wb, styles, example_data['zones'] if example_data else None)
    
    print("Creating CENTROID_CONNECTORS sheet...")
    create_centroid_connectors_sheet(wb, styles, 
                                    example_data['centroid_connectors'] if example_data else None)
    
    print("Creating TRAFFIC_COUNTS sheet...")
    create_traffic_counts_sheet(wb, styles, 
                                example_data['traffic_counts'] if example_data else None)
    
    print("Creating DISTANCE_MATRIX sheet...")
    create_distance_matrix_sheet(wb, styles, 
                                 example_data['zones'] if example_data else None)

    print("Creating PKJI_LOOKUP sheet...")
    create_pkji_lookup_sheet(wb, styles)
    
    # Save workbook
    wb.save(output_path)
    print(f"✓ Template saved: {output_path}")
    
    # Print summary
    print("\n" + "="*70)
    print("TEMPLATE GENERATION COMPLETE")
    print("="*70)
    print(f"File: {output_path}")
    print(f"Sheets: {len(wb.sheetnames)}")
    print(f"Example data: {'Yes (Magelang)' if include_example else 'No (empty template)'}")
    print("\nNext steps:")
    print("1. Open template in Excel")
    print("2. Read INSTRUCTIONS sheet carefully")
    print("3. Fill in data sheets in order (1_NODES → 5_TRAFFIC_COUNTS)")
    print("4. Validate with validation script before import")
    print("="*70)


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='Generate network template for OD Matrix application',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Generate empty template
  python generate_network_template.py --output Network_Template_Empty.xlsx
  
  # Generate template with Magelang example data
  python generate_network_template.py --output Network_Template_Magelang.xlsx --example
        """
    )
    
    parser.add_argument('--output', '-o', required=True,
                       help='Output Excel file path')
    parser.add_argument('--example', '-e', action='store_true',
                       help='Include Magelang example data')
    
    args = parser.parse_args()
    
    generate_template(args.output, args.example)


if __name__ == '__main__':
    main()
