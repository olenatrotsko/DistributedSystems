import logging
import grpc
from proto import communication_pb2
from shared.ack import Ack

logger = logging.getLogger("master.transport")

class GrpcTransport:
    def __init__(self, grpc_manager):
        self._grpc = grpc_manager

    def send(self, node_id, message_id, message) -> Ack:
        logger.info(f"Sending message to node ({node_id}) ID: {message_id}")
        try:
            response = self._grpc.send_message(node_id, message_id, message)
        except grpc.RpcError as exc:
            reason = exc.details() or str(exc)
            logger.error(f"Message delivery to node ({node_id}) failed: {reason}")
            return Ack(False, reason)

        if response.status == communication_pb2.STATUS_SUCCESS:
            logger.info(f"Node ({node_id}) accepted the message")
            return Ack(True, response.message_id)

        logger.error(f"Node ({node_id}) rejected the message: {response.error}")
        return Ack(False, response.message_id)

    def heartbeat(self, node_id) -> bool:
        logger.info(f"Heartbeat to node ({node_id})")
        try:
            response = self._grpc.send_heartbeat(node_id)
        except grpc.RpcError as exc:
            reason = exc.details() or str(exc)
            logger.error(f"Heartbeat to node ({node_id}) failed: {reason}")
            return False

        if response.healthy:
            return True

        return False
