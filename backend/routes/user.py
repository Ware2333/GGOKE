import uuid
import hashlib
from flask import Blueprint, request, jsonify
from db import get_db_connection
from utils.cache import verify_token as redis_verify_token
from datetime import datetime
from utils.security import api_rate_limit

user_bp = Blueprint('user', __name__)

def require_auth(f):
    """JWT认证装饰器 - 通过Redis验证token"""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get('Authorization', '').replace('Bearer ', '')
        if not token:
            return jsonify({'code': 1, 'msg': '未提供token'}), 401
        user_info = redis_verify_token(token)
        if not user_info:
            return jsonify({'code': 1, 'msg': 'token无效或已过期'}), 401
        request.current_user = user_info
        return f(*args, **kwargs)
    return decorated

def require_admin(f):
    """管理员权限装饰器"""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get('Authorization', '').replace('Bearer ', '')
        if not token:
            return jsonify({'code': 1, 'msg': '未提供token'}), 401
        user_info = redis_verify_token(token)
        if not user_info:
            return jsonify({'code': 1, 'msg': 'token无效或已过期'}), 401
        if user_info.get('username') != 'admin':
            return jsonify({'code': 1, 'msg': '权限不足，仅管理员可操作'}), 403
        request.current_user = user_info
        return f(*args, **kwargs)
    return decorated

@user_bp.route('/list', methods=['GET'])
@require_auth
@api_rate_limit()
def get_user_list():
    """获取用户列表（分页）"""
    page = request.args.get('page', 1, type=int)
    page_size = request.args.get('page_size', 10, type=int)
    keyword = request.args.get('keyword', '', type=str)
    
    offset = (page - 1) * page_size
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            if keyword:
                cursor.execute(
                    'SELECT COUNT(*) as total FROM sys_user WHERE user_name LIKE %s',
                    (f'%{keyword}%',)
                )
            else:
                cursor.execute('SELECT COUNT(*) as total FROM sys_user')
            total = cursor.fetchone()['total']
            
            if keyword:
                cursor.execute('''
                    SELECT id, user_name, create_time, update_time 
                    FROM sys_user 
                    WHERE user_name LIKE %s
                    ORDER BY id 
                    LIMIT %s OFFSET %s
                ''', (f'%{keyword}%', page_size, offset))
            else:
                cursor.execute('''
                    SELECT id, user_name, create_time, update_time 
                    FROM sys_user 
                    ORDER BY id 
                    LIMIT %s OFFSET %s
                ''', (page_size, offset))
            
            users = cursor.fetchall()
            for u in users:
                u['create_time'] = u['create_time'].strftime('%Y-%m-%d %H:%M:%S') if u['create_time'] else None
                u['update_time'] = u['update_time'].strftime('%Y-%m-%d %H:%M:%S') if u['update_time'] else None
            
            return jsonify({
                'code': 0,
                'data': {
                    'list': users,
                    'total': total,
                    'page': page,
                    'page_size': page_size
                }
            })
    finally:
        conn.close()

@user_bp.route('/<int:user_id>', methods=['GET'])
@require_auth
@api_rate_limit()
def get_user(user_id):
    """获取单个用户"""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute('''
                SELECT id, user_name, create_time, update_time 
                FROM sys_user WHERE id = %s
            ''', (user_id,))
            user = cursor.fetchone()
            if not user:
                return jsonify({'code': 1, 'msg': '用户不存在'}), 404
            
            user['create_time'] = user['create_time'].strftime('%Y-%m-%d %H:%M:%S') if user['create_time'] else None
            user['update_time'] = user['update_time'].strftime('%Y-%m-%d %H:%M:%S') if user['update_time'] else None
            
            return jsonify({'code': 0, 'data': user})
    finally:
        conn.close()

@user_bp.route('', methods=['POST'])
@require_auth
@api_rate_limit()
def create_user():
    """创建用户"""
    data = request.get_json()
    
    if not data.get('user_name'):
        return jsonify({'code': 1, 'msg': '用户名不能为空'}), 400
    
    if not data.get('password'):
        return jsonify({'code': 1, 'msg': '密码不能为空'}), 400
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute('SELECT id FROM sys_user WHERE user_name = %s', (data['user_name'],))
            if cursor.fetchone():
                return jsonify({'code': 1, 'msg': '用户名已存在'}), 400
            
            salt = uuid.uuid4().hex
            password_hash = hashlib.sha256(f"{data['password']}{salt}".encode()).hexdigest()
            
            cursor.execute('''
                INSERT INTO sys_user (user_name, password, salt, create_time, update_time)
                VALUES (%s, %s, %s, %s, %s)
            ''', (
                data['user_name'],
                password_hash,
                salt,
                datetime.now(),
                datetime.now()
            ))
            conn.commit()
            
            return jsonify({'code': 0, 'msg': '创建成功', 'data': {'id': cursor.lastrowid}})
    finally:
        conn.close()

@user_bp.route('/<int:user_id>', methods=['PUT'])
@require_auth
@api_rate_limit()
def update_user(user_id):
    """更新用户"""
    data = request.get_json()
    
    # 密码修改需要管理员权限
    if data.get('password'):
        token = request.headers.get('Authorization', '').replace('Bearer ', '')
        user_info = redis_verify_token(token)
        if not user_info or user_info.get('username') != 'admin':
            return jsonify({'code': 1, 'msg': '权限不足，仅管理员可修改密码'}), 403
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute('SELECT id FROM sys_user WHERE id = %s', (user_id,))
            if not cursor.fetchone():
                return jsonify({'code': 1, 'msg': '用户不存在'}), 404
            
            if data.get('user_name'):
                cursor.execute('SELECT id FROM sys_user WHERE user_name = %s AND id != %s', 
                             (data['user_name'], user_id))
                if cursor.fetchone():
                    return jsonify({'code': 1, 'msg': '用户名已存在'}), 400
            
            updates = []
            params = []
            
            if data.get('user_name'):
                updates.append('user_name = %s')
                params.append(data['user_name'])
            
            if data.get('password'):
                salt = uuid.uuid4().hex
                password_hash = hashlib.sha256(f"{data['password']}{salt}".encode()).hexdigest()
                updates.append('password = %s')
                updates.append('salt = %s')
                params.extend([password_hash, salt])
            
            updates.append('update_time = %s')
            params.append(datetime.now())
            params.append(user_id)
            
            cursor.execute(f'UPDATE sys_user SET {", ".join(updates)} WHERE id = %s', params)
            conn.commit()
            
            return jsonify({'code': 0, 'msg': '更新成功'})
    finally:
        conn.close()

@user_bp.route('/<int:user_id>', methods=['DELETE'])
@require_auth
@api_rate_limit()
def delete_user(user_id):
    """删除用户"""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute('DELETE FROM sys_user WHERE id = %s', (user_id,))
            conn.commit()
            
            if cursor.rowcount == 0:
                return jsonify({'code': 1, 'msg': '用户不存在'}), 404
            
            return jsonify({'code': 0, 'msg': '删除成功'})
    finally:
        conn.close()
