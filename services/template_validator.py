"""
Network Template Validator
Validates Excel template before importing to database

Usage:
    python validate_network_template.py Network_Template.xlsx
    python validate_network_template.py Network_Template.xlsx --verbose
"""
import argparse
import openpyxl
from typing import Dict, List, Tuple
import sys


class TemplateValidator:
    """Validates network template structure and data."""
    
    REQUIRED_SHEETS = [
        '1_NODES',
        '2_LINKS',
        '3_ZONES',
        '4_CENTROID_CONNECTORS',
        '5_TRAFFIC_COUNTS'
    ]
    
    REQUIRED_COLUMNS = {
        '1_NODES': ['ID', 'X', 'Y', 'Name', 'Type'],
        '2_LINKS': ['ID', 'From_Node', 'To_Node', 'Length_km', 'Lanes', 
                    'Width_m', 'Road_Type', 'Friction_Class', 'City_Size_Pop', 
                    'Capacity', 'Name'],
        '3_ZONES': ['ID', 'Name', 'Centroid_Node', 'X', 'Y'],
        '4_CENTROID_CONNECTORS': ['ID', 'Zone_ID', 'Node_ID', 'Length_km', 
                                   'Capacity', 'Direction'],
        '5_TRAFFIC_COUNTS': ['ID', 'Link_ID', 'Volume', 'Direction', 'Date', 'Time_Period']
    }
    
    VALID_NODE_TYPES = ['intersection', 'centroid', 'external']
    VALID_ROAD_TYPES = ['Arterial', 'Collector', 'Local', 
                       '2/2-TT', '4/2-T', '6/2-T', 'One-Way']
    VALID_DIRECTIONS = ['in', 'out', 'both', 'AB', 'BA']
    
    def __init__(self, filepath: str, verbose: bool = False):
        """
        Initialize validator.
        
        Args:
            filepath: Path to Excel template
            verbose: Print detailed information
        """
        self.filepath = filepath
        self.verbose = verbose
        self.errors = []
        self.warnings = []
        self.wb = None
        
    def validate(self) -> Dict:
        """
        Run all validation checks.
        
        Returns:
            Dict with validation results:
            {
                'valid': bool,
                'errors': List[str],
                'warnings': List[str],
                'summary': Dict
            }
        """
        print(f"Validating template: {self.filepath}")
        print("="*70)
        
        try:
            self.wb = openpyxl.load_workbook(self.filepath)
        except Exception as e:
            self.errors.append(f"Cannot open file: {e}")
            return self._build_result()
        
        # Run validation checks
        self._check_structure()
        
        if not self.errors:  # Only continue if structure is valid
            self._check_nodes()
            self._check_links()
            self._check_zones()
            self._check_centroid_connectors()
            self._check_traffic_counts()
            self._check_referential_integrity()
        
        return self._build_result()
    
    def _check_structure(self):
        """Check that required sheets and columns exist."""
        print("\n[1/6] Checking structure...")
        
        # Check sheets
        for sheet_name in self.REQUIRED_SHEETS:
            if sheet_name not in self.wb.sheetnames:
                self.errors.append(f"Missing required sheet: {sheet_name}")
            else:
                # Check columns
                ws = self.wb[sheet_name]
                header_row = 4 if sheet_name == '4_CENTROID_CONNECTORS' else 3
                headers = [cell.value for cell in ws[header_row]]
                
                required_cols = self.REQUIRED_COLUMNS[sheet_name]
                for col in required_cols:
                    if col not in headers:
                        self.errors.append(f"Sheet '{sheet_name}': Missing column '{col}'")
        
        if not self.errors:
            print("  ✓ All required sheets and columns present")
    
    def _check_nodes(self):
        """Validate nodes data."""
        print("\n[2/6] Checking NODES...")
        
        ws = self.wb['1_NODES']
        headers = [cell.value for cell in ws[3]]
        
        # Get column indices
        id_col = headers.index('ID') + 1
        x_col = headers.index('X') + 1
        y_col = headers.index('Y') + 1
        type_col = headers.index('Type') + 1
        
        node_ids = set()
        node_count = 0
        
        for row_idx in range(4, ws.max_row + 1):
            node_id = ws.cell(row=row_idx, column=id_col).value
            
            # Skip empty rows
            if node_id is None:
                continue
            
            node_count += 1
            
            # Check ID is integer
            if not isinstance(node_id, int):
                self.errors.append(f"Node row {row_idx}: ID must be integer, got {type(node_id)}")
            
            # Check for duplicate IDs
            if node_id in node_ids:
                self.errors.append(f"Node row {row_idx}: Duplicate ID {node_id}")
            node_ids.add(node_id)
            
            # Check X coordinate
            x = ws.cell(row=row_idx, column=x_col).value
            if not isinstance(x, (int, float)):
                self.errors.append(f"Node {node_id}: X must be numeric")
            elif not (-180 <= x <= 180):
                self.warnings.append(f"Node {node_id}: X coordinate {x} outside valid range [-180, 180]")
            
            # Check Y coordinate
            y = ws.cell(row=row_idx, column=y_col).value
            if not isinstance(y, (int, float)):
                self.errors.append(f"Node {node_id}: Y must be numeric")
            elif not (-90 <= y <= 90):
                self.warnings.append(f"Node {node_id}: Y coordinate {y} outside valid range [-90, 90]")
            
            # Check type
            node_type = ws.cell(row=row_idx, column=type_col).value
            if node_type not in self.VALID_NODE_TYPES:
                self.errors.append(f"Node {node_id}: Invalid type '{node_type}'. "
                                  f"Must be one of {self.VALID_NODE_TYPES}")
        
        if node_count == 0:
            self.errors.append("NODES sheet is empty!")
        else:
            print(f"  ✓ {node_count} nodes validated")
            self._node_ids = node_ids  # Store for referential integrity check
    
    def _check_links(self):
        """Validate links data."""
        print("\n[3/6] Checking LINKS...")
        
        ws = self.wb['2_LINKS']
        headers = [cell.value for cell in ws[3]]
        
        # Get column indices
        id_col = headers.index('ID') + 1
        from_col = headers.index('From_Node') + 1
        to_col = headers.index('To_Node') + 1
        length_col = headers.index('Length_km') + 1
        lanes_col = headers.index('Lanes') + 1
        capacity_col = headers.index('Capacity') + 1
        road_type_col = headers.index('Road_Type') + 1
        
        # Optional check for PKJI params if capacity is 0
        friction_idx = headers.index('Friction_Class') + 1 if 'Friction_Class' in headers else None
        city_idx = headers.index('City_Size_Pop') + 1 if 'City_Size_Pop' in headers else None
        
        link_ids = set()
        link_count = 0
        zero_capacity_count = 0
        
        for row_idx in range(4, ws.max_row + 1):
            link_id = ws.cell(row=row_idx, column=id_col).value
            
            # Skip empty rows
            if link_id is None:
                continue
            
            link_count += 1
            
            # Check ID is integer
            if not isinstance(link_id, int):
                self.errors.append(f"Link row {row_idx}: ID must be integer")
            
            # Check for duplicate IDs
            if link_id in link_ids:
                self.errors.append(f"Link row {row_idx}: Duplicate ID {link_id}")
            link_ids.add(link_id)
            
            # Check From_Node
            from_node = ws.cell(row=row_idx, column=from_col).value
            if not isinstance(from_node, int):
                self.errors.append(f"Link {link_id}: From_Node must be integer")
            
            # Check To_Node
            to_node = ws.cell(row=row_idx, column=to_col).value
            if not isinstance(to_node, int):
                self.errors.append(f"Link {link_id}: To_Node must be integer")
            
            # Check for self-loops
            if from_node == to_node:
                self.warnings.append(f"Link {link_id}: Self-loop (From_Node = To_Node = {from_node})")
            
            # Check Length
            length = ws.cell(row=row_idx, column=length_col).value
            if not isinstance(length, (int, float)):
                self.errors.append(f"Link {link_id}: Length_km must be numeric")
            elif length <= 0:
                self.errors.append(f"Link {link_id}: Length_km must be > 0, got {length}")
            elif length > 50:
                self.warnings.append(f"Link {link_id}: Length {length} km seems very long")
            
            # Check Lanes
            lanes = ws.cell(row=row_idx, column=lanes_col).value
            if not isinstance(lanes, int):
                self.errors.append(f"Link {link_id}: Lanes must be integer")
            elif lanes <= 0:
                self.errors.append(f"Link {link_id}: Lanes must be > 0, got {lanes}")
            elif lanes > 8:
                self.warnings.append(f"Link {link_id}: {lanes} lanes seems unusual")
            
            # Check Capacity (CRITICAL!)
            capacity = ws.cell(row=row_idx, column=capacity_col).value
            # Check Capacity (CRITICAL!)
            capacity = ws.cell(row=row_idx, column=capacity_col).value
            
            # PKJI logic: Allow 0 if parameters are present
            friction_val = ws.cell(row=row_idx, column=friction_idx).value if friction_idx else None
            city_val = ws.cell(row=row_idx, column=city_idx).value if city_idx else None
            
            if (capacity is None or capacity == 0):
                if friction_val and city_val:
                    # OK, valid for calculation
                    pass 
                else:
                    self.errors.append(f"Link {link_id}: Capacity is 0 and missing PKJI parameters (Friction/City).")
                    zero_capacity_count += 1
            elif not isinstance(capacity, (int, float)):
                self.errors.append(f"Link {link_id}: Capacity must be numeric")
            elif capacity < 0:
                self.errors.append(f"Link {link_id}: Capacity cannot be negative")
            
            # Check Road_Type
            road_type = ws.cell(row=row_idx, column=road_type_col).value
            if road_type not in self.VALID_ROAD_TYPES:
                self.errors.append(f"Link {link_id}: Invalid Road_Type '{road_type}'. "
                                  f"Must be one of {self.VALID_ROAD_TYPES}")
        
        if link_count == 0:
            self.errors.append("LINKS sheet is empty!")
        else:
            print(f"  ✓ {link_count} links validated")
            if zero_capacity_count > 0:
                print(f"  ✗ {zero_capacity_count} links have ZERO CAPACITY (CRITICAL ERROR!)")
            self._link_ids = link_ids  # Store for referential integrity check
    
    def _check_zones(self):
        """Validate zones data."""
        print("\n[4/6] Checking ZONES...")
        
        ws = self.wb['3_ZONES']
        headers = [cell.value for cell in ws[3]]
        
        # Get column indices
        id_col = headers.index('ID') + 1
        centroid_col = headers.index('Centroid_Node') + 1
        
        zone_ids = set()
        zone_count = 0
        
        for row_idx in range(4, ws.max_row + 1):
            zone_id = ws.cell(row=row_idx, column=id_col).value
            
            # Skip empty rows
            if zone_id is None:
                continue
            
            zone_count += 1
            
            # Check ID is integer
            if not isinstance(zone_id, int):
                self.errors.append(f"Zone row {row_idx}: ID must be integer")
            
            # Check for duplicate IDs
            if zone_id in zone_ids:
                self.errors.append(f"Zone row {row_idx}: Duplicate ID {zone_id}")
            zone_ids.add(zone_id)
            
            # Check Centroid_Node
            centroid = ws.cell(row=row_idx, column=centroid_col).value
            if not isinstance(centroid, int):
                self.errors.append(f"Zone {zone_id}: Centroid_Node must be integer")
        
        if zone_count == 0:
            self.errors.append("ZONES sheet is empty!")
        else:
            print(f"  ✓ {zone_count} zones validated")
            self._zone_ids = zone_ids  # Store for referential integrity check
    
    def _check_centroid_connectors(self):
        """Validate centroid connectors (CRITICAL!)."""
        print("\n[5/6] Checking CENTROID_CONNECTORS...")
        
        ws = self.wb['4_CENTROID_CONNECTORS']
        headers = [cell.value for cell in ws[4]]  # Row 4 due to warning row
        
        # Get column indices
        id_col = headers.index('ID') + 1
        zone_col = headers.index('Zone_ID') + 1
        node_col = headers.index('Node_ID') + 1
        capacity_col = headers.index('Capacity') + 1
        direction_col = headers.index('Direction') + 1
        
        connector_count = 0
        zones_with_connectors = set()
        
        for row_idx in range(5, ws.max_row + 1):  # Start at row 5
            conn_id = ws.cell(row=row_idx, column=id_col).value
            
            # Skip empty rows
            if conn_id is None:
                continue
            
            connector_count += 1
            
            # Check Zone_ID
            zone_id = ws.cell(row=row_idx, column=zone_col).value
            if not isinstance(zone_id, int):
                self.errors.append(f"Connector {conn_id}: Zone_ID must be integer")
            else:
                zones_with_connectors.add(zone_id)
            
            # Check Node_ID
            node_id = ws.cell(row=row_idx, column=node_col).value
            if not isinstance(node_id, int):
                self.errors.append(f"Connector {conn_id}: Node_ID must be integer")
            
            # Check Capacity
            capacity = ws.cell(row=row_idx, column=capacity_col).value
            if not isinstance(capacity, (int, float)):
                self.errors.append(f"Connector {conn_id}: Capacity must be numeric")
            elif capacity <= 0:
                self.errors.append(f"Connector {conn_id}: Capacity must be > 0")
            
            # Check Direction
            direction = ws.cell(row=row_idx, column=direction_col).value
            if direction not in self.VALID_DIRECTIONS[:3]:  # Only 'in', 'out', 'both'
                self.errors.append(f"Connector {conn_id}: Invalid Direction '{direction}'. "
                                  f"Must be 'in', 'out', or 'both'")
        
        if connector_count == 0:
            self.errors.append("CENTROID_CONNECTORS sheet is empty! Network will not work!")
        else:
            print(f"  ✓ {connector_count} connectors validated")
            
            # CRITICAL: Check each zone has at least one connector
            if hasattr(self, '_zone_ids'):
                zones_without_connectors = self._zone_ids - zones_with_connectors
                if zones_without_connectors:
                    self.errors.append(
                        f"CRITICAL: Zones {sorted(zones_without_connectors)} "
                        f"have NO centroid connectors! MaxEnt will NOT converge!"
                    )
                else:
                    print(f"  ✓ All {len(self._zone_ids)} zones have connectors")
    
    def _check_traffic_counts(self):
        """Validate traffic counts data."""
        print("\n[6/6] Checking TRAFFIC_COUNTS...")
        
        ws = self.wb['5_TRAFFIC_COUNTS']
        headers = [cell.value for cell in ws[3]]
        
        # Get column indices
        id_col = headers.index('ID') + 1
        link_col = headers.index('Link_ID') + 1
        volume_col = headers.index('Volume') + 1
        direction_col = headers.index('Direction') + 1
        
        count_data = 0
        
        for row_idx in range(4, ws.max_row + 1):
            count_id = ws.cell(row=row_idx, column=id_col).value
            
            # Skip empty rows
            if count_id is None:
                continue
            
            count_data += 1
            
            # Check Link_ID
            link_id = ws.cell(row=row_idx, column=link_col).value
            if not isinstance(link_id, int):
                self.errors.append(f"Count {count_id}: Link_ID must be integer")
            
            # Check Volume
            volume = ws.cell(row=row_idx, column=volume_col).value
            if not isinstance(volume, (int, float)):
                self.errors.append(f"Count {count_id}: Volume must be numeric")
            elif volume < 0:
                self.errors.append(f"Count {count_id}: Volume cannot be negative")
            
            # Check Direction
            direction = ws.cell(row=row_idx, column=direction_col).value
            if direction not in ['AB', 'BA']:
                self.errors.append(f"Count {count_id}: Invalid Direction '{direction}'. "
                                  "Must be 'AB' or 'BA'")
        
        if count_data == 0:
            self.warnings.append("TRAFFIC_COUNTS sheet is empty. Cannot calibrate without data.")
        else:
            print(f"  ✓ {count_data} traffic counts validated")
    
    def _check_referential_integrity(self):
        """Check that references between sheets are valid."""
        print("\nChecking referential integrity...")
        
        # Check Links reference valid Nodes
        if hasattr(self, '_link_ids') and hasattr(self, '_node_ids'):
            ws_links = self.wb['2_LINKS']
            headers = [cell.value for cell in ws_links[3]]
            from_col = headers.index('From_Node') + 1
            to_col = headers.index('To_Node') + 1
            id_col = headers.index('ID') + 1
            
            for row_idx in range(4, ws_links.max_row + 1):
                link_id = ws_links.cell(row=row_idx, column=id_col).value
                if link_id is None:
                    continue
                
                from_node = ws_links.cell(row=row_idx, column=from_col).value
                to_node = ws_links.cell(row=row_idx, column=to_col).value
                
                if from_node not in self._node_ids:
                    self.errors.append(f"Link {link_id}: From_Node {from_node} not found in NODES")
                
                if to_node not in self._node_ids:
                    self.errors.append(f"Link {link_id}: To_Node {to_node} not found in NODES")
        
        # Check Traffic Counts reference valid Links
        if hasattr(self, '_link_ids'):
            ws_counts = self.wb['5_TRAFFIC_COUNTS']
            headers = [cell.value for cell in ws_counts[3]]
            link_col = headers.index('Link_ID') + 1
            id_col = headers.index('ID') + 1
            
            for row_idx in range(4, ws_counts.max_row + 1):
                count_id = ws_counts.cell(row=row_idx, column=id_col).value
                if count_id is None:
                    continue
                
                link_id = ws_counts.cell(row=row_idx, column=link_col).value
                
                if link_id not in self._link_ids:
                    self.errors.append(f"Count {count_id}: Link_ID {link_id} not found in LINKS")
        
        print("  ✓ Referential integrity checked")
    
    def _build_result(self) -> Dict:
        """Build validation result dictionary."""
        valid = len(self.errors) == 0
        
        summary = {
            'total_errors': len(self.errors),
            'total_warnings': len(self.warnings),
            'nodes': len(self._node_ids) if hasattr(self, '_node_ids') else 0,
            'links': len(self._link_ids) if hasattr(self, '_link_ids') else 0,
            'zones': len(self._zone_ids) if hasattr(self, '_zone_ids') else 0,
        }
        
        return {
            'valid': valid,
            'errors': self.errors,
            'warnings': self.warnings,
            'summary': summary
        }


def print_validation_results(results: Dict):
    """Print validation results in a readable format."""
    print("\n" + "="*70)
    print("VALIDATION RESULTS")
    print("="*70)
    
    summary = results['summary']
    print(f"\nSummary:")
    print(f"  Nodes: {summary['nodes']}")
    print(f"  Links: {summary['links']}")
    print(f"  Zones: {summary['zones']}")
    print(f"  Errors: {summary['total_errors']}")
    print(f"  Warnings: {summary['total_warnings']}")
    
    if results['errors']:
        print(f"\n❌ ERRORS ({len(results['errors'])}):")
        for i, error in enumerate(results['errors'], 1):
            print(f"  {i}. {error}")
    
    if results['warnings']:
        print(f"\n⚠️  WARNINGS ({len(results['warnings'])}):")
        for i, warning in enumerate(results['warnings'], 1):
            print(f"  {i}. {warning}")
    
    print("\n" + "="*70)
    
    if results['valid']:
        print("✅ VALIDATION PASSED - Template is ready for import!")
    else:
        print("❌ VALIDATION FAILED - Fix errors before importing!")
    
    print("="*70)


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='Validate network template before import'
    )
    
    parser.add_argument('template', help='Path to Excel template file')
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='Print detailed information')
    
    args = parser.parse_args()
    
    # Run validation
    validator = TemplateValidator(args.template, args.verbose)
    results = validator.validate()
    
    # Print results
    print_validation_results(results)
    
    # Exit with appropriate code
    sys.exit(0 if results['valid'] else 1)


if __name__ == '__main__':
    main()
