class CaptureError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def malformed(message: str = "The capture is malformed or truncated.") -> CaptureError:
    return CaptureError(422, "invalid_capture", message)
