"""
安全中间件模块
包含：IP限流、请求频率控制、安全头、日志记录等
"""
import time
import json
import re
from functools import wraps
from flask import request, jsonify, current_app, g
from utils.cache import get_redis


class RateLimiter:
    """基于Redis的限流器"""
    
    @staticmethod
    def is_allowed(key, limit, window):
        """
        检查是否允许请求
        :param key: 限流key（如 ip:192.168.1.1 或 user:123）
        :param limit: 时间窗口内允许的最大请求数
        :param window: 时间窗口（秒）
        :return: (是否允许, 剩余次数, 重置时间)
        """
        try:
            r = get_redis()
            current = r.get(key)
            
            if current is None:
                # 首次请求
                r.setex(key, window, 1)
                return True, limit - 1, window
            else:
                current = int(current)
                if current >= limit:
                    # 超过限制
                    ttl = r.ttl(key)
                    return False, 0, ttl
                else:
                    # 增加计数
                    r.incr(key)
                    ttl = r.ttl(key)
                    return True, limit - current - 1, ttl
        except Exception as e:
            print(f'Rate limiter error: {e}')
            return True, 0, 0  # Redis故障时放行
    
    @staticmethod
    def is_blocked(key):
        """检查IP是否被黑名单封锁"""
        try:
            r = get_redis()
            return r.exists(f'blocked:{key}')
        except Exception as e:
            print(f'Block check error: {e}')
            return False
    
    @staticmethod
    def block_ip(ip, duration=3600, reason=''):
        """
        封锁IP
        :param ip: IP地址
        :param duration: 封锁时长（秒）
        :param reason: 封锁原因
        """
        try:
            r = get_redis()
            block_info = {
                'ip': ip,
                'reason': reason,
                'time': time.strftime('%Y-%m-%d %H:%M:%S'),
                'duration': duration
            }
            r.setex(f'blocked:{ip}', duration, json.dumps(block_info))
            print(f'[SECURITY] IP blocked: {ip}, reason: {reason}, duration: {duration}s')
        except Exception as e:
            print(f'Block IP error: {e}')


class SecurityMiddleware:
    """安全中间件"""
    
    # 危险SQL关键词
    SQL_INJECTION_PATTERNS = [
        r'(\b(SELECT|INSERT|UPDATE|DELETE|DROP|UNION|ALTER|CREATE|EXEC)\b.*\b(FROM|INTO|WHERE|TABLE|DATABASE)\b)',
        r'(--|;|/\*|\*/|@@|@)',
        r'(\b(OR|AND)\b\s+\d+\s*=\s*\d+)',
    ]
    
    # 危险XSS模式
    XSS_PATTERNS = [
        r'<script[^>]*>.*?</script>',
        r'javascript:',
        r'on\w+\s*=',
        r'<iframe[^>]*>',
        r'<object[^>]*>',
        r'<embed[^>]*>',
    ]
    
    # 敏感路径
    SENSITIVE_PATHS = ['/api/auth/login', '/api/wx/login', '/api/wx/register']
    
    @staticmethod
    def check_sql_injection(text):
        """检查SQL注入"""
        if not text:
            return False
        for pattern in SecurityMiddleware.SQL_INJECTION_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return True
        return False
    
    @staticmethod
    def check_xss(text):
        """检查XSS攻击"""
        if not text:
            return False
        for pattern in SecurityMiddleware.XSS_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return True
        return False
    
    @staticmethod
    def get_client_ip():
        """获取真实客户端IP"""
        # 优先从X-Forwarded-For获取（经过代理时）
        forwarded_for = request.headers.get('X-Forwarded-For')
        if forwarded_for:
            return forwarded_for.split(',')[0].strip()
        # 从X-Real-IP获取（Nginx代理时）
        real_ip = request.headers.get('X-Real-IP')
        if real_ip:
            return real_ip
        # 直接从request获取
        return request.remote_addr or '0.0.0.0'
    
    @staticmethod
    def log_security_event(event_type, details):
        """记录安全事件"""
        ip = SecurityMiddleware.get_client_ip()
        user_agent = request.headers.get('User-Agent', '')
        path = request.path
        timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
        
        log_entry = {
            'time': timestamp,
            'ip': ip,
            'event': event_type,
            'path': path,
            'details': details,
            'user_agent': user_agent
        }
        
        # 打印到控制台
        print(f'[SECURITY] {json.dumps(log_entry, ensure_ascii=False)}')
        
        # 存储到Redis（最近1000条）
        try:
            r = get_redis()
            r.lpush('security_logs', json.dumps(log_entry, ensure_ascii=False))
            r.ltrim('security_logs', 0, 999)  # 只保留最近1000条
        except Exception as e:
            print(f'Log security event error: {e}')


def rate_limit(limit=60, window=60, key_func=None):
    """
    限流装饰器
    :param limit: 时间窗口内最大请求数
    :param window: 时间窗口（秒）
    :param key_func: 自定义key生成函数
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # 生成限流key
            if key_func:
                key = key_func()
            else:
                ip = SecurityMiddleware.get_client_ip()
                key = f'rate:{ip}:{request.endpoint}'
            
            # 检查是否被封锁
            if RateLimiter.is_blocked(ip):
                SecurityMiddleware.log_security_event('BLOCKED_IP_ACCESS', {'ip': ip})
                return jsonify({'code': 1, 'msg': '访问被拒绝'}), 403
            
            # 检查限流
            allowed, remaining, reset_time = RateLimiter.is_allowed(key, limit, window)
            
            if not allowed:
                SecurityMiddleware.log_security_event('RATE_LIMIT_EXCEEDED', {
                    'ip': ip,
                    'limit': limit,
                    'window': window,
                    'endpoint': request.endpoint
                })
                
                # 超过限制3倍，封锁IP
                try:
                    r = get_redis()
                    current = int(r.get(key) or 0)
                    if current >= limit * 3:
                        RateLimiter.block_ip(ip, duration=3600, reason=f'超过限流限制3倍: {current}/{limit}')
                        return jsonify({'code': 1, 'msg': '访问过于频繁，已被临时封锁'}), 429
                except:
                    pass
                
                response = jsonify({
                    'code': 1, 
                    'msg': '请求过于频繁，请稍后再试',
                    'retry_after': reset_time
                })
                response.status_code = 429
                response.headers['Retry-After'] = str(reset_time)
                return response
            
            # 添加限流头
            g.rate_limit = limit
            g.rate_remaining = remaining
            g.rate_reset = reset_time
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def login_rate_limit():
    """登录接口专用限流（更严格）"""
    return rate_limit(limit=5, window=60)  # 每分钟最多5次登录尝试


def api_rate_limit():
    """普通API接口限流"""
    return rate_limit(limit=60, window=60)  # 每分钟最多60次请求


def security_headers(response):
    """添加安全响应头"""
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    response.headers['Content-Security-Policy'] = "default-src 'self'; img-src 'self' data: https:; style-src 'self' 'unsafe-inline'"
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    
    # 添加限流信息头
    if hasattr(g, 'rate_limit'):
        response.headers['X-RateLimit-Limit'] = str(g.rate_limit)
        response.headers['X-RateLimit-Remaining'] = str(g.rate_remaining)
        response.headers['X-RateLimit-Reset'] = str(g.rate_reset)
    
    return response


def validate_request_data(data):
    """
    验证请求数据安全性
    :return: (是否安全, 错误信息)
    """
    if not data:
        return True, None
    
    # 检查字符串类型的数据
    def check_value(value, path=''):
        if isinstance(value, str):
            # 检查SQL注入
            if SecurityMiddleware.check_sql_injection(value):
                return False, f'检测到SQL注入尝试: {path}'
            # 检查XSS
            if SecurityMiddleware.check_xss(value):
                return False, f'检测到XSS攻击: {path}'
            # 检查长度
            if len(value) > 10000:
                return False, f'数据过长: {path}'
        elif isinstance(value, dict):
            for k, v in value.items():
                safe, msg = check_value(v, f'{path}.{k}')
                if not safe:
                    return False, msg
        elif isinstance(value, (list, tuple)):
            for i, v in enumerate(value):
                safe, msg = check_value(v, f'{path}[{i}]')
                if not safe:
                    return False, msg
        return True, None
    
    if isinstance(data, dict):
        for k, v in data.items():
            safe, msg = check_value(v, k)
            if not safe:
                return False, msg
    
    return True, None


def init_security(app):
    """初始化安全中间件"""
    
    @app.before_request
    def before_request():
        """请求前检查"""
        ip = SecurityMiddleware.get_client_ip()
        
        # 检查IP是否被封锁
        if RateLimiter.is_blocked(ip):
            SecurityMiddleware.log_security_event('BLOCKED_IP_ACCESS', {'ip': ip})
            return jsonify({'code': 1, 'msg': '访问被拒绝'}), 403
        
        # 记录请求日志（敏感路径）
        if request.path in SecurityMiddleware.SENSITIVE_PATHS:
            SecurityMiddleware.log_security_event('SENSITIVE_PATH_ACCESS', {
                'ip': ip,
                'path': request.path,
                'method': request.method
            })
        
        # 检查请求体大小（限制10MB）
        if request.content_length and request.content_length > 10 * 1024 * 1024:
            SecurityMiddleware.log_security_event('LARGE_REQUEST', {
                'ip': ip,
                'size': request.content_length
            })
            return jsonify({'code': 1, 'msg': '请求体过大'}), 413
    
    @app.after_request
    def after_request(response):
        """请求后处理"""
        # 添加安全头
        response = security_headers(response)
        
        # 隐藏服务器信息
        response.headers['Server'] = ''
        
        return response
