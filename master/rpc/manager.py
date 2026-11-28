import logging

from secondary_node import SecondaryNode

from .client import GRPCClient

logger = logging.getLogger("rpc.client")


class GRPCClientManager:
    def __init__(self, nodes: list[SecondaryNode]):
        self.clients = {
            node.node_id: GRPCClient(node.domain)
            for node in nodes
        }
        logger.info(f"Establishing connection with: {nodes}")

    def get_client(self, node_id: str) -> GRPCClient:
        return self.clients[node_id]

    def send_message(self, node_id: str, message_id: int, message: str):
        return self.get_client(node_id).send_message(message_id, message)

    def send_heartbeat(self, node_id: str):
        return self.get_client(node_id).send_heartbeat()

    def close(self):
        for client in self.clients.values():
            client.close()
