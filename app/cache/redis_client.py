import redis
import json
from app.utils.config import get_config
from app.utils.logger import get_logger

log = get_logger(__name__)

class RedisCache:
    def __init__(self):
        self.url = get_config().redis_url
        try:
            self.client = redis.Redis.from_url(self.url, decode_responses=True)
            self.client.ping()
        except redis.ConnectionError as e:
            log.error(f"Redis connection failed: {e}")
            self.client = None

    def get(self, key: str):
        if not self.client: return None
        val = self.client.get(key)
        if val:
            try:
                return json.loads(val)
            except json.JSONDecodeError:
                return val
        return None

    def set(self, key: str, value: any, ttl: int = 3600):
        if not self.client: return
        if isinstance(value, (dict, list)):
            value = json.dumps(value)
        self.client.setex(key, ttl, value)

    def measure_hit_rate(self) -> dict:
        if not self.client: return {"hits": 0, "misses": 0}
        info = self.client.info("stats")
        hits = info.get("keyspace_hits", 0)
        misses = info.get("keyspace_misses", 0)
        total = hits + misses
        rate = (hits / total) * 100 if total > 0 else 0
        return {"hits": hits, "misses": misses, "hit_rate_pct": rate}

redis_cache = RedisCache()
