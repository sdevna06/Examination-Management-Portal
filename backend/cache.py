"""Redis cache with expiry. If Redis is not running the app keeps working (cache is skipped)."""
import json
import time
import redis
import config

_client = None
_down_until = 0


def _r():
    global _client, _down_until
    if time.time() < _down_until:
        return None
    try:
        if _client is None:
            _client = redis.Redis.from_url(config.REDIS_URL, socket_connect_timeout=0.3,
                                           socket_timeout=0.5, decode_responses=True)
        _client.ping()
        return _client
    except Exception:
        _client = None
        _down_until = time.time() + 10  # retry in 10s, avoids slowing every request
        return None


def redis_available():
    return _r() is not None


def cached(key, ttl, loader):
    """Return cached JSON for key, otherwise call loader(), store with TTL and return."""
    r = _r()
    if r:
        try:
            hit = r.get("emp:" + key)
            if hit is not None:
                return json.loads(hit)
        except Exception:
            pass
    value = loader()
    if r:
        try:
            r.setex("emp:" + key, ttl, json.dumps(value))
        except Exception:
            pass
    return value


def invalidate(*patterns):
    r = _r()
    if not r:
        return
    try:
        for p in patterns:
            if p.endswith("*"):
                for k in r.scan_iter("emp:" + p):
                    r.delete(k)
            else:
                r.delete("emp:" + p)
    except Exception:
        pass


def invalidate_exam(exam_id=None):
    invalidate("exams:public", "landing")
    invalidate(f"exam:{exam_id}:*" if exam_id else "exam:*")
