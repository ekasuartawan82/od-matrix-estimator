"""
Network Repository
==================

Data access for network nodes and links.
"""

from typing import List, Optional, Dict
from sqlalchemy.orm import Session

from od_matrix_app.database.models import NetworkNode, NetworkLink
from od_matrix_app.repositories.base import BaseRepository


class NetworkNodeRepository(BaseRepository[NetworkNode]):
    """Repository for network nodes."""

    def __init__(self, session: Session):
        super().__init__(NetworkNode, session)

    def get_by_project(self, project_id: int) -> List[NetworkNode]:
        """Get all nodes for a project."""
        return (
            self._session.query(NetworkNode)
            .filter_by(project_id=project_id)
            .order_by(NetworkNode.node_id)
            .all()
        )

    def get_centroids(self, project_id: int) -> List[NetworkNode]:
        """Get centroid nodes for a project."""
        return (
            self._session.query(NetworkNode)
            .filter_by(project_id=project_id, is_centroid=True)
            .all()
        )

    def get_by_node_id(self, project_id: int, node_id: int) -> Optional[NetworkNode]:
        """Get node by user-facing node_id."""
        return (
            self._session.query(NetworkNode)
            .filter_by(project_id=project_id, node_id=node_id)
            .first()
        )


class NetworkLinkRepository(BaseRepository[NetworkLink]):
    """Repository for network links."""

    def __init__(self, session: Session):
        super().__init__(NetworkLink, session)

    def get_by_project(self, project_id: int) -> List[NetworkLink]:
        """Get all links for a project."""
        from sqlalchemy.orm import joinedload
        return (
            self._session.query(NetworkLink)
            .filter_by(project_id=project_id)
            .options(joinedload(NetworkLink.source_node), joinedload(NetworkLink.target_node))
            .order_by(NetworkLink.link_id)
            .all()
        )

    def get_by_link_id(self, project_id: int, link_id: int) -> Optional[NetworkLink]:
        """Get link by user-facing link_id."""
        return (
            self._session.query(NetworkLink)
            .filter_by(project_id=project_id, link_id=link_id)
            .first()
        )

    def get_links_with_counts(self, project_id: int) -> List[NetworkLink]:
        """Get links that have traffic counts."""
        from od_matrix_app.database.models import TrafficCount

        return (
            self._session.query(NetworkLink)
            .join(TrafficCount, NetworkLink.id == TrafficCount.link_id)
            .filter(NetworkLink.project_id == project_id)
            .distinct()
            .all()
        )
