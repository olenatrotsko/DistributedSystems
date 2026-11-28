from dataclasses import dataclass
from enum import Enum


class NodeStatus(str, Enum):
    HEALTHY = "healthy"
    SUSPECTED = "suspected"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


@dataclass
class SecondaryNode:
    node_id: str
    domain: str
    status: NodeStatus = NodeStatus.UNKNOWN
