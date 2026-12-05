"""Retry broker candle fetches that fail because the access rate was exceeded."""
import time


def is_rate_limit_error(exc) -> bool:
    """True when a broker response is an access-rate rejection."""
    text = str(exc).lower()
    if "exceeding access rate" in text or "too many requests" in text:
        return True
    if "access denied" in text and "rate" in text:
        return True
    if "rate limit" in text or "ratelimit" in text:
        return True
    return False


def payload_is_rate_limited(payload) -> bool:
    """True when a JSON body is a rate-limit rejection instead of candles."""
    if not isinstance(payload, dict):
        return False
    blob = " ".join(
        str(payload.get(key) or "")
        for key in ("message", "errorcode", "error", "status")
    )
    return is_rate_limit_error(blob)


def call_with_rate_limit_retry(fn, attempts: int = 5):
    """Call ``fn`` and retry when the broker refuses for access rate.

    The last attempt's exception is re-raised. A rate-limit payload on the
    last attempt is returned so the caller can treat it as "no candles".
    """
    last_exc = None
    for attempt in range(max(1, attempts)):
        try:
            result = fn()
        except Exception as exc:
            last_exc = exc
            if not is_rate_limit_error(exc) or attempt >= attempts - 1:
                raise
            time.sleep(min(1.5 * (2 ** attempt), 12.0))
            continue
        if payload_is_rate_limited(result) and attempt < attempts - 1:
            time.sleep(min(1.5 * (2 ** attempt), 12.0))
            continue
        return result
    if last_exc is not None:
        raise last_exc
    return None
