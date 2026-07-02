import redis
import json
from flask import current_app

def get_redis():
    """获取Redis连接"""
    config = current_app.config['REDIS_CONFIG']
    return redis.Redis(
        host=config['host'],
        port=config['port'],
        password=config['password'],
        db=config['db'],
        decode_responses=True
    )

def cache_get(key):
    """从缓存获取数据"""
    try:
        r = get_redis()
        data = r.get(key)
        if data:
            return json.loads(data)
    except Exception as e:
        print(f'Redis cache_get error: {e}')
    return None

def cache_set(key, value, expire=300):
    """设置缓存数据"""
    try:
        r = get_redis()
        r.setex(key, expire, json.dumps(value, ensure_ascii=False))
        return True
    except Exception as e:
        print(f'Redis cache_set error: {e}')
        return False

def cache_delete(key):
    """删除缓存"""
    try:
        r = get_redis()
        r.delete(key)
        return True
    except Exception as e:
        print(f'Redis cache_delete error: {e}')
        return False

def cache_delete_pattern(pattern):
    """删除匹配模式的缓存"""
    try:
        r = get_redis()
        keys = r.keys(pattern)
        if keys:
            r.delete(*keys)
        return True
    except Exception as e:
        print(f'Redis cache_delete_pattern error: {e}')
        return False

def store_token(token, user_info, expire=86400):
    """存储用户token到Redis"""
    try:
        r = get_redis()
        key = f'token:{token}'
        r.setex(key, expire, json.dumps(user_info, ensure_ascii=False))
        return True
    except Exception as e:
        print(f'Redis store_token error: {e}')
        return False

def verify_token(token):
    """验证token是否在Redis中存在"""
    try:
        r = get_redis()
        key = f'token:{token}'
        data = r.get(key)
        if data:
            # 刷新过期时间
            r.expire(key, 86400)
            return json.loads(data)
    except Exception as e:
        print(f'Redis verify_token error: {e}')
    return None

def remove_token(token):
    """删除token（退出登录）"""
    try:
        r = get_redis()
        r.delete(f'token:{token}')
        return True
    except Exception as e:
        print(f'Redis remove_token error: {e}')
        return False
