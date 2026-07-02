from flask import Blueprint, request, jsonify
from db import get_db_connection
from utils.cache import verify_token as redis_verify_token
from functools import wraps
from datetime import timedelta
import uuid
import hashlib
from routes.wx import get_presigned_url

wx_admin_bp = Blueprint('wx_admin', __name__)

def require_auth(f):
    """JWT认证装饰器 - 通过Redis验证token"""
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

@wx_admin_bp.route('/users', methods=['GET'])
@require_auth
def get_wx_users():
    """获取小程序用户列表"""
    page = request.args.get('page', 1, type=int)
    page_size = request.args.get('page_size', 10, type=int)
    keyword = request.args.get('keyword', '', type=str)
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            # 构建查询条件
            where_clause = ""
            params = []
            
            if keyword:
                where_clause = "WHERE nick_name LIKE %s OR phone LIKE %s"
                params = [f'%{keyword}%', f'%{keyword}%']
            
            # 查询总数
            count_sql = f"SELECT COUNT(*) as total FROM wx_user {where_clause}"
            cursor.execute(count_sql, params)
            total = cursor.fetchone()['total']
            
            # 查询列表
            offset = (page - 1) * page_size
            list_sql = f"""
                SELECT id, openid, nick_name, avatar_url, phone, 
                       create_time, update_time
                FROM wx_user 
                {where_clause}
                ORDER BY create_time DESC
                LIMIT %s OFFSET %s
            """
            cursor.execute(list_sql, params + [page_size, offset])
            users = cursor.fetchall()
            
            # 转换时间格式并生成头像预签名URL
            for user in users:
                if user['create_time']:
                    user['create_time'] = user['create_time'].strftime('%Y-%m-%d %H:%M:%S')
                if user['update_time']:
                    user['update_time'] = user['update_time'].strftime('%Y-%m-%d %H:%M:%S')
                
                # 为头像生成预签名URL（5分钟有效期）
                if user.get('avatar_url'):
                    try:
                        user['avatar_url'] = get_presigned_url(user['avatar_url'], expires=timedelta(minutes=5))
                    except Exception as e:
                        print(f'生成头像预签名URL失败: {e}')
                        user['avatar_url'] = ''
            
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

@wx_admin_bp.route('/users/<int:user_id>', methods=['GET'])
@require_auth
def get_wx_user(user_id):
    """获取小程序用户详情"""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT id, openid, nick_name, avatar_url, phone,
                       create_time, update_time
                FROM wx_user 
                WHERE id = %s
            """, (user_id,))
            user = cursor.fetchone()
            
            if not user:
                return jsonify({'code': 1, 'msg': '用户不存在'}), 404
            
            # 转换时间格式
            if user['create_time']:
                user['create_time'] = user['create_time'].strftime('%Y-%m-%d %H:%M:%S')
            if user['update_time']:
                user['update_time'] = user['update_time'].strftime('%Y-%m-%d %H:%M:%S')
            
            return jsonify({'code': 0, 'data': user})
    finally:
        conn.close()

@wx_admin_bp.route('/users/<int:user_id>', methods=['DELETE'])
@require_auth
def delete_wx_user(user_id):
    """删除小程序用户"""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            # 先检查用户是否存在
            cursor.execute("SELECT id FROM wx_user WHERE id = %s", (user_id,))
            if not cursor.fetchone():
                return jsonify({'code': 1, 'msg': '用户不存在'}), 404
            
            # 删除用户
            cursor.execute("DELETE FROM wx_user WHERE id = %s", (user_id,))
            conn.commit()
            
            return jsonify({'code': 0, 'msg': '删除成功'})
    finally:
        conn.close()

@wx_admin_bp.route('/users/<int:user_id>/reset-password', methods=['PUT'])
@require_admin
def reset_wx_user_password(user_id):
    """重置小程序用户密码（仅管理员）"""
    data = request.get_json()
    new_password = data.get('password', '').strip() if data else ''
    
    if not new_password:
        return jsonify({'code': 1, 'msg': '新密码不能为空'}), 400
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute('SELECT id FROM wx_user WHERE id = %s', (user_id,))
            if not cursor.fetchone():
                return jsonify({'code': 1, 'msg': '用户不存在'}), 404
            
            salt = uuid.uuid4().hex
            password_hash = hashlib.sha256(f"{new_password}{salt}".encode()).hexdigest()
            
            cursor.execute(
                'UPDATE wx_user SET password = %s, salt = %s, update_time = NOW() WHERE id = %s',
                (password_hash, salt, user_id)
            )
            conn.commit()
            
            return jsonify({'code': 0, 'msg': '密码重置成功'})
    finally:
        conn.close()

@wx_admin_bp.route('/login-logs', methods=['GET'])
@require_admin
def get_login_logs():
    """获取登录日志列表（分页）"""
    page = request.args.get('page', 1, type=int)
    page_size = request.args.get('page_size', 10, type=int)
    user_type = request.args.get('user_type', '', type=str)
    keyword = request.args.get('keyword', '', type=str)
    
    offset = (page - 1) * page_size
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            # 构建查询条件
            where_clause = ""
            params = []
            
            if user_type:
                where_clause = "WHERE user_type = %s"
                params.append(user_type)
            
            if keyword:
                if where_clause:
                    where_clause += " AND (user_name LIKE %s OR ip LIKE %s)"
                else:
                    where_clause = "WHERE (user_name LIKE %s OR ip LIKE %s)"
                params.extend([f'%{keyword}%', f'%{keyword}%'])
            
            # 查询总数
            count_sql = f"SELECT COUNT(*) as total FROM login_log {where_clause}"
            cursor.execute(count_sql, params)
            total = cursor.fetchone()['total']
            
            # 查询列表
            list_sql = f"""
                SELECT id, user_type, user_id, user_name, login_type, 
                       ip, user_agent, status, message, create_time
                FROM login_log 
                {where_clause}
                ORDER BY create_time DESC
                LIMIT %s OFFSET %s
            """
            cursor.execute(list_sql, params + [page_size, offset])
            logs = cursor.fetchall()
            
            # 转换时间格式
            for log in logs:
                if log['create_time']:
                    log['create_time'] = log['create_time'].strftime('%Y-%m-%d %H:%M:%S')
            
            return jsonify({
                'code': 0,
                'data': {
                    'list': logs,
                    'total': total,
                    'page': page,
                    'page_size': page_size
                }
            })
    finally:
        conn.close()
