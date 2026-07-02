import uuid
import hashlib
from flask import Blueprint, request, jsonify
from db import get_db_connection
from utils.jwt import generate_token, decode_token
from utils.captcha import generate_captcha, verify_captcha
from utils.cache import store_token, verify_token as redis_verify_token, remove_token
from utils.security import login_rate_limit, api_rate_limit, validate_request_data, SecurityMiddleware
from datetime import datetime

auth_bp = Blueprint('auth', __name__)

def record_login_log(user_type, user_id, user_name, login_type, ip, user_agent, status, message):
    """记录登录日志"""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute('''
                INSERT INTO login_log 
                (user_type, user_id, user_name, login_type, ip, user_agent, status, message, create_time)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ''', (user_type, user_id, user_name, login_type, ip, user_agent, status, message, datetime.now()))
            conn.commit()
    except Exception as e:
        print(f'记录登录日志失败: {e}')
    finally:
        conn.close()

@auth_bp.route('/captcha', methods=['GET'])
@api_rate_limit()
def get_captcha():
    """生成验证码"""
    captcha_id = str(uuid.uuid4())
    img_base64 = generate_captcha(captcha_id)
    return jsonify({
        'code': 0,
        'data': {
            'captcha_id': captcha_id,
            'image': img_base64
        }
    })

@auth_bp.route('/login', methods=['POST'])
@login_rate_limit()
def login():
    """登录"""
    data = request.get_json()
    
    # 验证请求数据安全性
    is_safe, error_msg = validate_request_data(data)
    if not is_safe:
        SecurityMiddleware.log_security_event('SQL_INJECTION_ATTEMPT', {
            'ip': SecurityMiddleware.get_client_ip(),
            'details': error_msg
        })
        return jsonify({'code': 1, 'msg': '请求参数不合法'}), 400
    
    username = data.get('username', '').strip()
    password = data.get('password', '')
    captcha_id = data.get('captcha_id', '')
    captcha_code = data.get('captcha_code', '')
    
    # 获取客户端信息
    client_ip = SecurityMiddleware.get_client_ip()
    user_agent = request.headers.get('User-Agent', '')[:500]
    
    if not username or not password:
        record_login_log('admin', None, username, 'password', client_ip, user_agent, 0, '用户名和密码不能为空')
        return jsonify({'code': 1, 'msg': '用户名和密码不能为空'}), 400
    
    if not captcha_id or not captcha_code:
        record_login_log('admin', None, username, 'password', client_ip, user_agent, 0, '验证码不能为空')
        return jsonify({'code': 1, 'msg': '验证码不能为空'}), 400
    
    if not verify_captcha(captcha_id, captcha_code):
        record_login_log('admin', None, username, 'password', client_ip, user_agent, 0, '验证码错误')
        return jsonify({'code': 1, 'msg': '验证码错误'}), 400
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                'SELECT id, user_name, password, salt FROM sys_user WHERE user_name = %s',
                (username,)
            )
            user = cursor.fetchone()
            
            if not user:
                record_login_log('admin', None, username, 'password', client_ip, user_agent, 0, '用户不存在')
                return jsonify({'code': 1, 'msg': '用户不存在'}), 401
            
            salt = user['salt'] or ''
            hashed_input = hashlib.sha256(f"{password}{salt}".encode()).hexdigest()
            
            if hashed_input != user['password']:
                record_login_log('admin', user['id'], username, 'password', client_ip, user_agent, 0, '密码错误')
                return jsonify({'code': 1, 'msg': '密码错误'}), 401
            
            # 生成JWT token
            token = generate_token(user['id'], user['user_name'])
            
            # 存储到Redis，24小时过期
            user_info = {
                'user_id': user['id'],
                'username': user['user_name']
            }
            store_token(token, user_info, expire=86400)
            
            # 记录登录成功日志
            record_login_log('admin', user['id'], username, 'password', client_ip, user_agent, 1, '登录成功')
            
            return jsonify({
                'code': 0,
                'data': {
                    'token': token,
                    'user_id': user['id'],
                    'username': user['user_name']
                }
            })
    finally:
        conn.close()

@auth_bp.route('/verify', methods=['POST'])
def verify_token():
    """验证token"""
    token = request.headers.get('Authorization', '').replace('Bearer ', '')
    if not token:
        return jsonify({'code': 1, 'msg': '未提供token'}), 401
    
    user_info = redis_verify_token(token)
    if not user_info:
        return jsonify({'code': 1, 'msg': 'token无效或已过期'}), 401
    
    return jsonify({
        'code': 0,
        'data': user_info
    })

@auth_bp.route('/logout', methods=['POST'])
def logout():
    """退出登录"""
    token = request.headers.get('Authorization', '').replace('Bearer ', '')
    if token:
        remove_token(token)
    return jsonify({'code': 0, 'msg': '已退出登录'})

@auth_bp.route('/menus', methods=['GET'])
def get_user_menus():
    """获取当前用户的菜单列表"""
    token = request.headers.get('Authorization', '').replace('Bearer ', '')
    if not token:
        return jsonify({'code': 1, 'msg': '未提供token'}), 401
    
    user_info = redis_verify_token(token)
    if not user_info:
        return jsonify({'code': 1, 'msg': 'token无效或已过期'}), 401
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute('''
                SELECT id, parent_id, menu_name, menu_type, path, component, icon, sort_order
                FROM sys_menu 
                WHERE visible = 1 AND status = 1
                ORDER BY parent_id, sort_order
            ''')
            menus = cursor.fetchall()
            
            def build_tree(items, parent_id=0):
                tree = []
                for item in items:
                    if item['parent_id'] == parent_id:
                        children = build_tree(items, item['id'])
                        if children:
                            item['children'] = children
                        tree.append(item)
                return tree
            
            return jsonify({'code': 0, 'data': build_tree(menus)})
    finally:
        conn.close()
