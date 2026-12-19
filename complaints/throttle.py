from django.core.cache import cache


TOO_MANY_MESSAGE = (
    "Too many attempts. Please wait a while and try again."
)


def client_ip(request):
    # REMOTE_ADDR can't be spoofed by the client the way
    # X-Forwarded-For can. Behind a proxy or load balancer,
    # configure this properly before deployment.
    return request.META.get("REMOTE_ADDR", "unknown")


def too_many_attempts(key, limit, window):
    """Record one attempt for `key`; return True if over the limit.

    The counter resets `window` seconds after the first attempt.
    """
    cache_key = f"throttle:{key}"

    if cache.add(cache_key, 1, timeout=window):
        return False

    try:
        count = cache.incr(cache_key)
    except ValueError:
        # The counter expired between add() and incr().
        cache.set(cache_key, 1, timeout=window)
        return False

    return count > limit