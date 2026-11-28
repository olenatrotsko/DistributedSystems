
import logging

import grpc

from proto import communication_pb2
from proto import communication_pb2_grpc

logger = logging.getLogger(__name__)


class GRPCClient:
    def __init__(self, address: str):
        self.channel = grpc.insecure_channel(address)
        self.stub = communication_pb2_grpc.NodeServiceStub(
            self.channel
        )
        self.address = address

    def send_message(self, message_id: int, message: str):
        response = self.stub.SendMessage(
            communication_pb2.MessageRequest(
                message_id=message_id,
                message=message,
            ),
            timeout=15.0,
        )
        return response

    def send_heartbeat(self):
        response = self.stub.Heartbeat(
            communication_pb2.HeartbeatRequest(),
            timeout=1.0,
        )
        return response

    def close(self):
        self.channel.close()
