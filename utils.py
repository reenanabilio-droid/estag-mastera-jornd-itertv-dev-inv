def safe_int(x, default=None):
    try:
        return int(x)
    except Exception:
        return default
