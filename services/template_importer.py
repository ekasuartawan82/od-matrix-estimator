"""
Network Template Importer
Imports validated Excel template into OD Matrix application database

Usage:
    from import_network_template import import_template
    
    result = import_template(
        project_id=1,
        template_path='Network_Template.xlsx',
        validate_first=True
    )
    
    if result['success']:
        print(f"Imported {result['summary']['nodes']} nodes, "
              f"{result['summary']['links']} links, "
              f"{result['summary']['zones']} zones")
"""
import openpyxl
from typing import Dict, List, Tuple
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

# Try to import calculator, handle if missing (e.g. tests)
try:
    from od_matrix_app.services.capacity_calculator import CapacityCalculator
except ImportError:
    CapacityCalculator = None



def import_template(
    project_id: int,
    template_path: str,
    validate_first: bool = True,
    uow = None
) -> Dict:
    """
    Import network data from Excel template.
    
    Args:
        project_id: Target project ID
        template_path: Path to Excel template
        validate_first: Run validation before import
        uow: UnitOfWork instance (if None, creates new one)
        
    Returns:
        Dict with import results:
        {
            'success': bool,
            'summary': {
                'nodes': int,
                'links': int,
                'zones': int,
                'connectors': int,
                'counts': int
            },
            'errors': List[str]
        }
    """
    logger.info(f"Importing template: {template_path} → Project {project_id}")
    
    errors = []
    summary = {
        'nodes': 0,
        'links': 0,
        'zones': 0,
        'connectors': 0,
        'counts': 0
    }
    
    # Validate first if requested
    if validate_first:
        from od_matrix_app.services.template_validator import TemplateValidator
        
        validator = TemplateValidator(template_path)
        results = validator.validate()
        
        if not results['valid']:
            return {
                'success': False,
                'summary': summary,
                'errors': results['errors']
            }
        
        logger.info("✓ Validation passed")
    
    # Load workbook
    try:
        wb = openpyxl.load_workbook(template_path)
    except Exception as e:
        errors.append(f"Cannot open file: {e}")
        return {'success': False, 'summary': summary, 'errors': errors}
    
    # Create UoW if not provided
    if uow is None:
        from od_matrix_app.repositories.unit_of_work import UnitOfWork
        uow = UnitOfWork()
        own_uow = True
    else:
        own_uow = False
    
    try:
        # Import in order: Nodes → Links → Zones → Connectors → Counts
        logger.info("Importing NODES...")
        nodes_imported, node_map = _import_nodes(wb, project_id, uow)
        summary['nodes'] = nodes_imported
        logger.info(f"  ✓ {nodes_imported} nodes imported")
        
        logger.info("Importing LINKS...")
        links_imported, link_map = _import_links(wb, project_id, uow, node_map)
        summary['links'] = links_imported
        logger.info(f"  ✓ {links_imported} links imported")
        
        logger.info("Importing ZONES...")
        zones_imported = _import_zones(wb, project_id, uow, node_map)
        summary['zones'] = zones_imported
        logger.info(f"  ✓ {zones_imported} zones imported")
        
        logger.info("Importing CENTROID_CONNECTORS...")
        connectors_imported = _import_centroid_connectors(wb, project_id, uow, node_map)
        summary['connectors'] = connectors_imported
        logger.info(f"  ✓ {connectors_imported} connectors imported")
        
        logger.info("Importing TRAFFIC_COUNTS...")
        counts_imported = _import_traffic_counts(wb, project_id, uow, link_map)
        summary['counts'] = counts_imported
        logger.info(f"  ✓ {counts_imported} counts imported")
        
        # Commit if we own the UoW
        if own_uow:
            uow.commit()
        
        logger.info("✅ Import complete!")
        
        return {
            'success': True,
            'summary': summary,
            'errors': []
        }
        
    except Exception as e:
        logger.exception("Import failed")
        if own_uow:
            uow.rollback()
        
        errors.append(f"Import failed: {e}")
        return {
            'success': False,
            'summary': summary,
            'errors': errors
        }
    
    finally:
        if own_uow:
            uow.session.close()


def _import_nodes(wb, project_id: int, uow) -> int:
    """Import nodes from template."""
    from od_matrix_app.database.models import NetworkNode
    
    ws = wb['1_NODES']
    headers = [cell.value for cell in ws[3]]
    
    # Get column indices
    id_col = headers.index('ID') + 1
    x_col = headers.index('X') + 1
    y_col = headers.index('Y') + 1
    name_col = headers.index('Name') + 1
    type_col = headers.index('Type') + 1
    
    count = 0
    
    for row_idx in range(4, ws.max_row + 1):
        node_id = ws.cell(row=row_idx, column=id_col).value
        
        if node_id is None:
            continue
        
        x = ws.cell(row=row_idx, column=x_col).value
        y = ws.cell(row=row_idx, column=y_col).value
        name = ws.cell(row=row_idx, column=name_col).value
        node_type = ws.cell(row=row_idx, column=type_col).value
        
        is_centroid = (node_type == 'centroid')
        
        # Create NetworkNode entity
        node = NetworkNode(
            id=None,  # Will be auto-assigned
            project_id=project_id,
            node_id=node_id,
            x=float(x),
            y=float(y),
            name=name or f"Node {node_id}",
            is_centroid=is_centroid
        )
        
        uow.network_nodes.add(node)
        count += 1
    
    # Flush to generate IDs
    uow.flush()
    
    # Build mapping (node_id -> db_id)
    all_nodes = uow.network_nodes.get_by_project(project_id)
    node_map = {int(n.node_id): n.id for n in all_nodes}
    
    return count, node_map


def _import_links(wb, project_id: int, uow, node_map: Dict[int, int]) -> Tuple[int, Dict[int, int]]:
    """Import links from template."""
    from od_matrix_app.database.models import NetworkLink
    
    ws = wb['2_LINKS']
    headers = [cell.value for cell in ws[3]]
    
    # Get column indices
    id_col = headers.index('ID') + 1
    from_col = headers.index('From_Node') + 1
    to_col = headers.index('To_Node') + 1
    length_col = headers.index('Length_km') + 1
    lanes_col = headers.index('Lanes') + 1
    width_col = headers.index('Width_m') + 1
    road_type_col = headers.index('Road_Type') + 1
    capacity_col = headers.index('Capacity') + 1
    name_col = headers.index('Name') + 1
    
    # Optional columns for PKJI and Speed
    friction_col = headers.index('Friction_Class') + 1 if 'Friction_Class' in headers else None
    city_col = headers.index('City_Size_Pop') + 1 if 'City_Size_Pop' in headers else None
    
    # Check for speed column variations
    speed_col = None
    for speed_header in ['Free_Flow_Speed', 'Speed_kmh', 'Speed']:
        if speed_header in headers:
            speed_col = headers.index(speed_header) + 1
            break
            
    count = 0
    
    for row_idx in range(4, ws.max_row + 1):
        link_id = ws.cell(row=row_idx, column=id_col).value
        
        if link_id is None:
            continue
        
        from_node = ws.cell(row=row_idx, column=from_col).value
        to_node = ws.cell(row=row_idx, column=to_col).value
        length = ws.cell(row=row_idx, column=length_col).value
        lanes = ws.cell(row=row_idx, column=lanes_col).value
        width = ws.cell(row=row_idx, column=width_col).value
        road_type = ws.cell(row=row_idx, column=road_type_col).value
        capacity = ws.cell(row=row_idx, column=capacity_col).value
        name = ws.cell(row=row_idx, column=name_col).value
        
        # Read Speed if available
        free_flow_speed = 40.0
        if speed_col:
            val = ws.cell(row=row_idx, column=speed_col).value
            if val and isinstance(val, (int, float)) and val > 0:
                free_flow_speed = float(val)

        
        if from_node not in node_map or to_node not in node_map:
            logger.warning(f"Link {link_id}: Node not found in map (From: {from_node}, To: {to_node})")
            continue

        # PKJI Capacity Calculation
        capacity_val = float(capacity) if capacity else 0.0
        
        if capacity_val <= 0 and friction_col and city_col and CapacityCalculator:
            friction_class = ws.cell(row=row_idx, column=friction_col).value
            city_size = ws.cell(row=row_idx, column=city_col).value
            
            if friction_class and city_size is not None:
                try:
                    # Determine split for 2/2-TT (assume 50/50 if unknown or complex)
                    # Future: Add Split % column if needed.
                    
                    calc_cap = CapacityCalculator.calculate_capacity(
                        road_type=road_type,
                        lanes=int(lanes),
                        width=float(width) if width else 7.0, # Default if missing
                        friction_class=friction_class,
                        city_size_pop=float(city_size)
                    )
                    
                    if calc_cap > 0:
                        capacity_val = calc_cap
                        logger.info(f"Link {link_id}: Calculated PKJI Capacity = {calc_cap}")
                except Exception as e:
                    logger.warning(f"Link {link_id}: Failed to calculate capacity: {e}")

        # Create NetworkLink entity
        link = NetworkLink(
            id=None,  # Will be auto-assigned
            project_id=project_id,
            link_id=link_id,
            source_node_id=node_map[from_node],
            target_node_id=node_map[to_node],
            length=float(length),
            lanes=int(lanes),
            # width=float(width) if width else None, # NetworkLink doesn't have width
            # road_type=road_type, # NetworkLink doesn't have road_type
            link_type='road',
            capacity=capacity_val,
            name=name or f"Link {link_id}",
            free_flow_speed=free_flow_speed
        )
        
        uow.network_links.add(link)
        count += 1
    
    # Flush to generate IDs
    uow.flush()
    
    # Build mapping (link_id -> db_id)
    all_links = uow.network_links.get_by_project(project_id)
    link_map = {int(l.link_id): l.id for l in all_links if l.link_type == 'road'}
    
    return count, link_map


def _import_zones(wb, project_id: int, uow, node_map: Dict[int, int]) -> int:
    """Import zones from template."""
    from od_matrix_app.database.models import Zone
    
    ws = wb['3_ZONES']
    headers = [cell.value for cell in ws[3]]
    
    # Get column indices
    id_col = headers.index('ID') + 1
    name_col = headers.index('Name') + 1
    centroid_col = headers.index('Centroid_Node') + 1
    x_col = headers.index('X') + 1
    y_col = headers.index('Y') + 1
    
    count = 0
    
    for row_idx in range(4, ws.max_row + 1):
        zone_id = ws.cell(row=row_idx, column=id_col).value
        
        if zone_id is None:
            continue
        
        name = ws.cell(row=row_idx, column=name_col).value
        centroid_node = ws.cell(row=row_idx, column=centroid_col).value
        x = ws.cell(row=row_idx, column=x_col).value
        y = ws.cell(row=row_idx, column=y_col).value
        
        # Create Zone entity
        zone = Zone(
            id=None,  # Will be auto-assigned
            project_id=project_id,
            zone_id=zone_id,
            name=name,
            # Assign PK to centroid_node_id if mapped
            centroid_node_id=node_map.get(centroid_node) if centroid_node else None,
            centroid_x=float(x) if x else None,
            centroid_y=float(y) if y else None
        )
        
        # Log warning if centroid not found but specified
        if centroid_node and centroid_node not in node_map:
            logger.warning(f"Zone {zone_id}: Centroid node {centroid_node} not found in map")
        
        uow.zones.add(zone)
        count += 1
    
    uow.flush()
    return count


def _import_centroid_connectors(wb, project_id: int, uow, node_map: Dict[int, int]) -> int:
    """Import centroid connectors from template."""
    from od_matrix_app.database.models import NetworkLink
    
    ws = wb['4_CENTROID_CONNECTORS']
    headers = [cell.value for cell in ws[4]]  # Row 4 due to warning
    
    # Get column indices
    id_col = headers.index('ID') + 1
    zone_col = headers.index('Zone_ID') + 1
    node_col = headers.index('Node_ID') + 1
    length_col = headers.index('Length_km') + 1
    capacity_col = headers.index('Capacity') + 1
    direction_col = headers.index('Direction') + 1
    
    count = 0
    
    # Get zone centroids mapping
    zones = uow.zones.get_by_project(project_id)
    zone_centroid_map = {z.zone_id: z.centroid_node for z in zones}
    
    for row_idx in range(5, ws.max_row + 1):
        conn_id = ws.cell(row=row_idx, column=id_col).value
        
        if conn_id is None:
            continue
        
        zone_id = ws.cell(row=row_idx, column=zone_col).value
        node_id = ws.cell(row=row_idx, column=node_col).value
        length = ws.cell(row=row_idx, column=length_col).value
        capacity = ws.cell(row=row_idx, column=capacity_col).value
        direction = ws.cell(row=row_idx, column=direction_col).value
        
        # Get centroid node for this zone
        centroid_node = zone_centroid_map.get(zone_id)
        
        if not centroid_node:
            logger.warning(f"Connector {conn_id}: Zone {zone_id} not found, skipping")
            continue
        
        # Determine from/to based on direction
        # Resolving PKs
        if node_id not in node_map or centroid_node not in node_map: # centroid_node needs to be looked up in node_map too!
             # Wait, zone_centroid_map stores USER ID of centroid.
             # We need to look THAT up in node_map.
             pass

        centroid_pk = node_map.get(centroid_node)
        node_pk = node_map.get(node_id)
        
        if not centroid_pk or not node_pk:
            logger.warning(f"Connector {conn_id}: Node PK not found")
            continue

        if direction == 'out':
            from_pk = centroid_pk
            to_pk = node_pk
        elif direction == 'in':
            from_pk = node_pk
            to_pk = centroid_pk
        else:  # 'both'
            # Create TWO links: centroid→node and node→centroid
            # First: centroid → network (outgoing)
            link_out = NetworkLink(
                id=None,
                project_id=project_id,
                link_id=conn_id * 10,  # Multiply to avoid collision
                source_node_id=centroid_pk,
                target_node_id=node_pk,
                length=float(length),
                lanes=1,
                width=None,
                link_type='connector',
                capacity=float(capacity),
                name=f"Zone {zone_id} → Node {node_id}",
                free_flow_speed=999.0
            )
            uow.network_links.add(link_out)
            count += 1
            
            # Second: network → centroid (incoming)
            link_in = NetworkLink(
                id=None,
                project_id=project_id,
                link_id=conn_id * 10 + 1,
                source_node_id=node_pk,
                target_node_id=centroid_pk,
                length=float(length),
                lanes=1,
                width=None,
                link_type='connector',
                capacity=float(capacity),
                name=f"Node {node_id} → Zone {zone_id}",
                free_flow_speed=999.0
            )
            uow.network_links.add(link_in)
            count += 1
            
            continue  # Skip single link creation below
        
        # Create single-direction connector
        link = NetworkLink(
            id=None,
            project_id=project_id,
            link_id=conn_id,
            source_node_id=from_pk,
            target_node_id=to_pk,
            length=float(length),
            lanes=1,
            width=None,
            link_type='connector',
            capacity=float(capacity),
            name=f"Connector {conn_id}",
            free_flow_speed=999.0
        )
        
        uow.network_links.add(link)
        count += 1
    
    return count


def _find_col_index(headers, candidates):
    """Find 1-based index of first matching candidate in headers."""
    headers_lower = [str(h).lower().strip() for h in headers]
    for cand in candidates:
        if cand.lower() in headers_lower:
            return headers_lower.index(cand.lower()) + 1
    return None

def _import_traffic_counts(wb, project_id: int, uow, link_map: Dict[int, int]) -> int:
    """Import traffic counts from template."""
    from od_matrix_app.database.models import TrafficCount
    
    ws = wb['5_TRAFFIC_COUNTS']
    headers = [cell.value for cell in ws[3]]
    
    # Flexible Column Mapping
    id_col = _find_col_index(headers, ['ID', 'count_id'])
    link_col = _find_col_index(headers, ['Link_ID', 'link_id'])
    volume_col = _find_col_index(headers, ['Volume', 'observed_volume', 'vol', 'total_volume'])
    direction_col = _find_col_index(headers, ['Direction', 'direction'])
    date_col = _find_col_index(headers, ['Date', 'count_date'])
    time_col = _find_col_index(headers, ['Time_Period', 'time_period'])
    reliability_col = _find_col_index(headers, ['Reliability', 'reliability']) # Read but maybe unused in model yet?

    # Check required
    if not link_col or not volume_col:
        logger.warning("Traffic Counts Sheet missing required Link_ID or Volume columns.")
        return 0
    
    count = 0
    
    for row_idx in range(4, ws.max_row + 1):
        # ID is optional essentially, but used for reference
        count_id = ws.cell(row=row_idx, column=id_col).value if id_col else None
        
        # If no explicit ID, use row index as proxy or skip if link_id missing
        link_id = ws.cell(row=row_idx, column=link_col).value
        
        if link_id is None:
            continue
            
        volume = ws.cell(row=row_idx, column=volume_col).value
        # Handle default direction if missing
        direction = ws.cell(row=row_idx, column=direction_col).value if direction_col else 'AB'
        date = ws.cell(row=row_idx, column=date_col).value if date_col else None
        time_period = ws.cell(row=row_idx, column=time_col).value if time_col else None
        
        link_pk = link_map.get(link_id)
        if not link_pk:
            # Maybe logger debug?
            continue
            
        # Parse date
        count_date = None
        if date:
            if isinstance(date, datetime):
                count_date = date
            else:
                try:
                    # Try YYYY-MM-DD
                    count_date = datetime.strptime(str(date), "%Y-%m-%d")
                except ValueError:
                    try:
                         # Try YYYYMMDD
                         count_date = datetime.strptime(str(date), "%Y%m%d")
                    except ValueError:
                        logger.warning(f"Count {count_id}: Could not parse date '{date}'")

        # Create TrafficCount entity
        traffic_count = TrafficCount(
            id=None,  # Will be auto-assigned
            project_id=project_id,
            link_id=link_pk, # Use PK
            volume=float(volume) if volume is not None else 0.0,
            direction=direction if direction in ['AB', 'BA'] else 'bidirectional',
            count_date=count_date,
            count_type=time_period or 'Peak Hour'
        )
        
        uow.traffic_counts.add(traffic_count)
        count += 1
    
    return count


# CLI interface
if __name__ == '__main__':
    import argparse
    import sys
    
    parser = argparse.ArgumentParser(
        description='Import network template to database'
    )
    
    parser.add_argument('template', help='Path to Excel template')
    parser.add_argument('--project', '-p', type=int, required=True,
                       help='Target project ID')
    parser.add_argument('--no-validate', action='store_true',
                       help='Skip validation (not recommended)')
    
    args = parser.parse_args()
    
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Run import
    result = import_template(
        project_id=args.project,
        template_path=args.template,
        validate_first=not args.no_validate
    )
    
    # Print results
    print("\n" + "="*70)
    print("IMPORT RESULTS")
    print("="*70)
    
    if result['success']:
        print("\n✅ IMPORT SUCCESSFUL!")
        print(f"\nSummary:")
        for key, value in result['summary'].items():
            print(f"  {key.capitalize()}: {value}")
    else:
        print("\n❌ IMPORT FAILED!")
        print(f"\nErrors:")
        for error in result['errors']:
            print(f"  - {error}")
        sys.exit(1)
    
    print("="*70)
