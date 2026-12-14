class PhisLensError(Exception):
    def __init__(self, message: str, *, status_code: int = 400, code: str = "request_error") -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
