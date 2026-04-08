import redis.asyncio as redis
from backend_fastapi.core.config import settings

# Initialize Redis connection pool
# Using the REDIS_URL from settings
redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)

# Prefix for user permissions cache
USER_PERMISSIONS_CACHE_PREFIX = "user:permissions:"

async def get_user_permissions_from_cache(user_id: int) -> set:
    """
    Get user permissions from Redis cache
    """
    cache_key = f"{USER_PERMISSIONS_CACHE_PREFIX}{user_id}"
    permissions = await redis_client.smembers(cache_key)
    return permissions if permissions else None

async def set_user_permissions_to_cache(user_id: int, permissions: set, expire: int = 3600):
    """
    Set user permissions to Redis cache
    Default expiration is 1 hour
    """
    cache_key = f"{USER_PERMISSIONS_CACHE_PREFIX}{user_id}"
    
    if not permissions:
        # If empty, just set a dummy value to prevent cache breakdown
        await redis_client.sadd(cache_key, "")
    else:
        # Pipeline for atomic operations
        async with redis_client.pipeline(transaction=True) as pipe:
            await pipe.delete(cache_key)
            await pipe.sadd(cache_key, *permissions)
            await pipe.expire(cache_key, expire)
            await pipe.execute()

async def clear_user_permissions_cache(user_id: int):
    """
    Clear user permissions cache
    """
    cache_key = f"{USER_PERMISSIONS_CACHE_PREFIX}{user_id}"
    await redis_client.delete(cache_key)

async def clear_all_user_permissions_cache():
    """
    Clear all user permissions cache (useful when role/menu definitions change)
    """
    # Use scan_iter for better performance than keys()
    async for key in redis_client.scan_iter(f"{USER_PERMISSIONS_CACHE_PREFIX}*"):
        await redis_client.delete(key)
