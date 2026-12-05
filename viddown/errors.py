"""VidDown exception types (CLI turns these into clean exit codes)."""
class VidDownError(Exception):
    """Base error shown without a traceback."""
class ValidationError(VidDownError):
    """Invalid user input (bad URL, option values)."""
class ExtractionError(VidDownError):
    """No downloadable media could be found at a URL."""
class DownloadError(VidDownError):
    """HTTP/network/OS failure while downloading."""
class UnsupportedError(VidDownError):
    """Stream/site uses encryption or a feature we refuse/ cannot handle."""
class ConfigError(VidDownError):
    """Config file present but invalid."""
