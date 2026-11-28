from flask import Flask

from master.exceptions import QuorumUnavailableError
from master.routes import bp as messages_bp


def create_app(master) -> Flask:
    app = Flask(__name__)
    app.extensions["master"] = master
    app.register_blueprint(messages_bp)

    @app.errorhandler(QuorumUnavailableError)
    def handle_quorum_unavailable(error):
        return {
            "error": "QUORUM_UNAVAILABLE",
            "message": str(error),
        }, 503

    return app


if __name__ == "__main__":
    from node import MasterNode
    from secondary_node import SecondaryNode
    from transport import GrpcTransport
    from rpc.manager import GRPCClientManager
    from shared.storage import MessageStorage
    from shared.logging_config import setup_logging

    setup_logging()
    secondary_1 = SecondaryNode(
        node_id="secondary-1",
        domain="secondary-1:50051"
    )
    secondary_2 = SecondaryNode(
        node_id="secondary-2",
        domain="secondary-2:50051"
    )
    nodes = [secondary_1, secondary_2]

    grpc_client_manager = GRPCClientManager(nodes)
    transport = GrpcTransport(grpc_client_manager)
    storage = MessageStorage()

    master = MasterNode(transport, nodes, storage)

    create_app(master).run(host="0.0.0.0", port=5000, use_reloader=False)
