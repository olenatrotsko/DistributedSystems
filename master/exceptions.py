class QuorumUnavailableError(Exception):
    def __init__(self, message: str = "Quorum is unavailable"):
        super().__init__(message)
