class ZillowBlockedError(RuntimeError):
    """Raised when Zillow returns a bot challenge instead of listing data."""
