"""Explicit expected row failures; programming/storage errors are not included."""


class ExpectedTaskError(RuntimeError):
    pass


class IKError(ExpectedTaskError):
    pass


class TaskInitializationError(ExpectedTaskError):
    pass


class CalibrationFailure(RuntimeError):
    pass
