"""Safe integration errors returned to tools and HTTP handlers."""


class IntegrationError(RuntimeError):
    """Raised when an external integration cannot complete a request."""


class IntegrationNotConfiguredError(IntegrationError):
    """Raised when required credentials or tokens are missing."""
