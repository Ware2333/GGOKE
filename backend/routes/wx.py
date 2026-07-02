from flask import Blueprint, request, jsonify, current_app
import hashlib
import uuid
import jwt
import os
import datetime
import requests
from db import get_db_connection
from utils.cache import store_token, verify_token as redis_verify_token
from functools import wraps
from minio import Minio
from datetime import timedelta
from utils.security import login_rate_limit, api_rate_limit, validate_request_data, SecurityMiddleware

wx_bp = Blueprint('wx', __name__)


def require_wx_auth(f):
    """小程序JWT认证装饰器"""
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get('Authorization', '').replace('Bearer ', '')
        if not token:
            return jsonify({'code': 1, 'msg': '未提供token'}), 401
        user_info = redis_verify_token(f'wx:{token}')
        if not user_info:
            return jsonify({'code': 1, 'msg': 'token无效或已过期'}), 401
        request.current_user = user_info
        return f(*args, **kwargs)
    return decorated

# 微信小程序配置
WX_APPID = os.getenv('WX_APPID', '')
WX_SECRET = os.getenv('WX_SECRET', '')

def get_minio():
    """获取MinIO客户端"""
    cfg = current_app.config['MINIO_CONFIG']
    return Minio(cfg['endpoint'], access_key=cfg['access_key'], secret_key=cfg['secret_key'], secure=cfg['secure'])

def get_presigned_url(object_name, expires=timedelta(hours=1)):
    """生成预签名URL（使用公网域名替换内部地址）"""
    minio_client = get_minio()
    bucket = current_app.config['MINIO_CONFIG']['bucket']
    url = minio_client.presigned_get_object(bucket, object_name, expires=expires)
    # 将内部地址替换为公网域名
    internal = current_app.config['MINIO_CONFIG']['endpoint']
    public = current_app.config['MINIO_CONFIG']['public_endpoint']
    secure = current_app.config['MINIO_CONFIG']['secure']
    scheme = 'https' if secure else 'http'
    url = url.replace(f'http://{internal}', f'{scheme}://{public}')
    return url

def record_wx_login_log(user_id, user_name, login_type, ip, user_agent, status, message):
    """记录小程序用户登录日志"""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute('''
                INSERT INTO login_log 
                (user_type, user_id, user_name, login_type, ip, user_agent, status, message, create_time)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ''', ('wx_user', user_id, user_name, login_type, ip, user_agent, status, message, datetime.datetime.now()))
            conn.commit()
    except Exception as e:
        print(f'记录小程序登录日志失败: {e}')
    finally:
        conn.close()

@wx_bp.route('/login', methods=['POST'])
@login_rate_limit()
def wx_login():
    """微信小程序登录（兼容旧接口）"""
    data = request.get_json()
    
    # 获取客户端信息
    client_ip = SecurityMiddleware.get_client_ip()
    user_agent = request.headers.get('User-Agent', '')[:500]
    
    # 验证请求数据安全性
    is_safe, error_msg = validate_request_data(data)
    if not is_safe:
        SecurityMiddleware.log_security_event('SQL_INJECTION_ATTEMPT', {
            'ip': SecurityMiddleware.get_client_ip(),
            'details': error_msg
        })
        return jsonify({'code': 1, 'msg': '请求参数不合法'}), 400
    
    code = data.get('code')
    if not code:
        record_wx_login_log(None, None, 'wx_code', client_ip, user_agent, 0, '缺少code参数')
        return jsonify({'code': 1, 'msg': '缺少code参数'}), 400
    
    # 调用微信接口获取openid
    wx_url = f'https://api.weixin.qq.com/sns/jscode2session?appid={WX_APPID}&secret={WX_SECRET}&js_code={code}&grant_type=authorization_code'
    try:
        resp = requests.get(wx_url, timeout=10)
        wx_data = resp.json()
    except Exception as e:
        record_wx_login_log(None, None, 'wx_code', client_ip, user_agent, 0, f'微信接口调用失败: {str(e)}')
        return jsonify({'code': 1, 'msg': f'微信接口调用失败: {str(e)}'}), 500
    
    if 'openid' not in wx_data:
        record_wx_login_log(None, None, 'wx_code', client_ip, user_agent, 0, f'微信登录失败: {wx_data.get("errmsg", "未知错误")}')
        return jsonify({'code': 1, 'msg': f'微信登录失败: {wx_data.get("errmsg", "未知错误")}'}), 400
    
    openid = wx_data['openid']
    session_key = wx_data.get('session_key', '')
    unionid = wx_data.get('unionid', '')
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            # 查找或创建用户
            cursor.execute('SELECT id, nick_name, avatar_url FROM wx_user WHERE openid = %s', (openid,))
            user = cursor.fetchone()
            
            if not user:
                # 创建新用户
                cursor.execute(
                    'INSERT INTO wx_user (openid, session_key, unionid) VALUES (%s, %s, %s)',
                    (openid, session_key, unionid)
                )
                conn.commit()
                user_id = cursor.lastrowid
                user = {'id': user_id, 'nick_name': None, 'avatar_url': None}
            else:
                user_id = user['id']
                # 更新session_key
                cursor.execute('UPDATE wx_user SET session_key = %s WHERE id = %s', (session_key, user_id))
                conn.commit()
            
            # 生成JWT token
            token = jwt.encode({
                'user_id': user_id,
                'openid': openid,
                'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=24)
            }, os.getenv('JWT_SECRET_KEY', 'default-secret'), algorithm='HS256')
            
            # 登录时动态生成头像预签名URL（与token有效期一致24小时）
            avatar_path = user.get('avatar_url', '')
            avatar_url = get_presigned_url(avatar_path) if avatar_path else ''
            
            # 存储到Redis
            user_info = {
                'user_id': user_id,
                'openid': openid,
                'nick_name': user.get('nick_name'),
                'avatar_url': avatar_url
            }
            store_token(f'wx:{token}', user_info, expire=86400)
            
            # 记录登录成功日志
            record_wx_login_log(user_id, user.get('nick_name'), 'wx_code', client_ip, user_agent, 1, '登录成功')
            
            return jsonify({
                'code': 0,
                'data': {
                    'token': token,
                    'user_info': user_info
                }
            })
    finally:
        conn.close()


@wx_bp.route('/login-by-account', methods=['POST'])
@login_rate_limit()
def login_by_account():
    """账号密码登录"""
    data = request.get_json()
    
    client_ip = SecurityMiddleware.get_client_ip()
    user_agent = request.headers.get('User-Agent', '')[:500]
    
    is_safe, error_msg = validate_request_data(data)
    if not is_safe:
        SecurityMiddleware.log_security_event('SQL_INJECTION_ATTEMPT', {
            'ip': SecurityMiddleware.get_client_ip(),
            'details': error_msg
        })
        return jsonify({'code': 1, 'msg': '请求参数不合法'}), 400
    
    account = data.get('account', '').strip()
    password = data.get('password', '')
    
    if not account or not password:
        record_wx_login_log(None, None, 'account', client_ip, user_agent, 0, '账号和密码不能为空')
        return jsonify({'code': 1, 'msg': '账号和密码不能为空'}), 400
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute('''
                SELECT id, account, password, salt, nick_name, avatar_url 
                FROM wx_user WHERE account = %s
            ''', (account,))
            user = cursor.fetchone()
            
            if not user:
                record_wx_login_log(None, None, 'account', client_ip, user_agent, 0, '用户不存在')
                return jsonify({'code': 1, 'msg': '用户不存在'}), 401
            
            salt = user['salt'] or ''
            hashed_input = hashlib.sha256(f"{password}{salt}".encode()).hexdigest()
            
            if hashed_input != user['password']:
                record_wx_login_log(user['id'], user.get('nick_name'), 'account', client_ip, user_agent, 0, '密码错误')
                return jsonify({'code': 1, 'msg': '密码错误'}), 401
            
            token = jwt.encode({
                'user_id': user['id'],
                'account': account,
                'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=24)
            }, os.getenv('JWT_SECRET_KEY', 'default-secret'), algorithm='HS256')
            
            avatar_path = user.get('avatar_url', '')
            avatar_url = get_presigned_url(avatar_path) if avatar_path else ''
            
            user_info = {
                'user_id': user['id'],
                'account': account,
                'nick_name': user.get('nick_name'),
                'avatar_url': avatar_url
            }
            store_token(f'wx:{token}', user_info, expire=86400)
            
            record_wx_login_log(user['id'], user.get('nick_name'), 'account', client_ip, user_agent, 1, '登录成功')
            
            return jsonify({
                'code': 0,
                'data': {
                    'token': token,
                    'user_info': user_info
                }
            })
    finally:
        conn.close()


@wx_bp.route('/register', methods=['POST'])
@login_rate_limit()
def register():
    """用户注册（支持头像文件上传）"""
    account = request.form.get('account', '').strip()
    password = request.form.get('password', '')
    nick_name = request.form.get('nick_name', '')
    openid = request.form.get('openid', '')
    avatar_file = request.files.get('avatar')
    
    if not account or not password:
        return jsonify({'code': 1, 'msg': '账号和密码不能为空'}), 400
    
    if not nick_name:
        return jsonify({'code': 1, 'msg': '昵称不能为空'}), 400
    
    if not avatar_file:
        return jsonify({'code': 1, 'msg': '头像不能为空'}), 400
    
    if not openid:
        return jsonify({'code': 1, 'msg': 'openid 不能为空'}), 400
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            # 检查账号是否已注册
            cursor.execute('SELECT id FROM wx_user WHERE account = %s', (account,))
            if cursor.fetchone():
                return jsonify({'code': 1, 'msg': '该账号已注册'}), 400
            
            # 检查 openid 是否已存在
            cursor.execute('SELECT id FROM wx_user WHERE openid = %s', (openid,))
            if cursor.fetchone():
                return jsonify({'code': 1, 'msg': '该微信账号已注册'}), 400
            
            # 上传头像到 MinIO
            try:
                minio_client = get_minio()
                bucket = current_app.config['MINIO_CONFIG']['bucket']
                
                # 生成唯一文件名
                ext = '.jpg'
                if avatar_file.filename:
                    ext = os.path.splitext(avatar_file.filename)[1] or '.jpg'
                object_name = f'avatars/{uuid.uuid4().hex}{ext}'
                
                # 上传到 MinIO
                file_data = avatar_file.read()
                from io import BytesIO
                minio_client.put_object(
                    bucket,
                    object_name,
                    BytesIO(file_data),
                    len(file_data),
                    content_type=avatar_file.content_type or 'image/jpeg'
                )
                
                # 存储相对路径（登录时动态生成预签名URL）
                avatar_path = object_name
                
            except Exception as e:
                return jsonify({'code': 1, 'msg': f'头像上传失败: {str(e)}'}), 500
            
            # 生成盐值和密码哈希
            salt = str(uuid.uuid4())[:8]
            hashed_password = hashlib.sha256(f"{password}{salt}".encode()).hexdigest()
            
            # 创建用户（存储头像相对路径）
            cursor.execute('''
                INSERT INTO wx_user (openid, account, password, salt, nick_name, avatar_url) 
                VALUES (%s, %s, %s, %s, %s, %s)
            ''', (openid, account, hashed_password, salt, nick_name, avatar_path))
            conn.commit()
            user_id = cursor.lastrowid
            
            # 生成JWT token
            token = jwt.encode({
                'user_id': user_id,
                'account': account,
                'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=24)
            }, os.getenv('JWT_SECRET_KEY', 'default-secret'), algorithm='HS256')
            
            # 登录时动态生成头像预签名URL
            avatar_url = get_presigned_url(avatar_path) if avatar_path else ''
            
            # 存储到Redis
            user_info = {
                'user_id': user_id,
                'account': account,
                'nick_name': nick_name,
                'avatar_url': avatar_url
            }
            store_token(f'wx:{token}', user_info, expire=86400)
            
            return jsonify({
                'code': 0,
                'msg': '注册成功',
                'data': {
                    'token': token,
                    'user_info': user_info
                }
            })
    finally:
        conn.close()

@wx_bp.route('/update-user', methods=['POST'])
@require_wx_auth
@api_rate_limit()
def update_user():
    """更新用户信息（授权后）"""
    token = request.headers.get('Authorization', '').replace('Bearer ', '')
    if not token:
        return jsonify({'code': 1, 'msg': '未提供token'}), 401
    
    from utils.cache import verify_token as redis_verify_token
    user_info = redis_verify_token(f'wx:{token}')
    if not user_info:
        return jsonify({'code': 1, 'msg': 'token无效或已过期'}), 401
    
    data = request.get_json()
    nick_name = data.get('nick_name', '')
    avatar_url = data.get('avatar_url', '')
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                'UPDATE wx_user SET nick_name = %s, avatar_url = %s WHERE id = %s',
                (nick_name, avatar_url, user_info['user_id'])
            )
            conn.commit()
            
            # 更新Redis中的用户信息
            user_info['nick_name'] = nick_name
            user_info['avatar_url'] = avatar_url
            store_token(f'wx:{token}', user_info, expire=86400)
            
            return jsonify({'code': 0, 'msg': '更新成功', 'data': user_info})
    finally:
        conn.close()

@wx_bp.route('/change-password', methods=['POST'])
@require_wx_auth
@api_rate_limit()
def change_password():
    """已登录用户修改密码"""
    user_info = request.current_user
    data = request.get_json()
    
    old_password = data.get('old_password', '')
    new_password = data.get('new_password', '')
    
    if not old_password or not new_password:
        return jsonify({'code': 1, 'msg': '旧密码和新密码不能为空'}), 400
    
    if len(new_password) < 6:
        return jsonify({'code': 1, 'msg': '新密码至少6位'}), 400
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute('''
                SELECT id, password, salt FROM wx_user WHERE id = %s
            ''', (user_info['user_id'],))
            user = cursor.fetchone()
            
            if not user:
                return jsonify({'code': 1, 'msg': '用户不存在'}), 404
            
            salt = user['salt'] or ''
            hashed_old = hashlib.sha256(f"{old_password}{salt}".encode()).hexdigest()
            
            if hashed_old != user['password']:
                return jsonify({'code': 1, 'msg': '旧密码错误'}), 400
            
            new_salt = str(uuid.uuid4())[:8]
            hashed_new = hashlib.sha256(f"{new_password}{new_salt}".encode()).hexdigest()
            
            cursor.execute(
                'UPDATE wx_user SET password = %s, salt = %s WHERE id = %s',
                (hashed_new, new_salt, user_info['user_id'])
            )
            conn.commit()
            
            return jsonify({'code': 0, 'msg': '密码修改成功'})
    finally:
        conn.close()


@wx_bp.route('/bind-phone', methods=['POST'])
@require_wx_auth
@api_rate_limit()
def bind_phone():
    """绑定手机号（通过微信授权获取手机号）"""
    user_info = request.current_user
    data = request.get_json()
    
    code = data.get('code', '')
    if not code:
        return jsonify({'code': 1, 'msg': '缺少授权code'}), 400
    
    # 调用微信接口获取手机号
    # 先获取 access_token
    try:
        token_url = f'https://api.weixin.qq.com/cgi-bin/token?grant_type=client_credential&appid={WX_APPID}&secret={WX_SECRET}'
        token_resp = requests.get(token_url, timeout=10)
        token_data = token_resp.json()
        access_token = token_data.get('access_token')
        if not access_token:
            return jsonify({'code': 1, 'msg': '获取微信access_token失败'}), 500
        
        # 用 code 换取手机号
        phone_url = f'https://api.weixin.qq.com/wxa/business/getuserphonenumber?access_token={access_token}'
        phone_resp = requests.post(phone_url, json={'code': code}, timeout=10)
        phone_data = phone_resp.json()
        
        if phone_data.get('errcode') != 0:
            return jsonify({'code': 1, 'msg': phone_data.get('errmsg', '获取手机号失败')}), 400
        
        phone_info = phone_data.get('phone_info', {})
        phone_number = phone_info.get('phoneNumber', '')
        
        if not phone_number:
            return jsonify({'code': 1, 'msg': '获取手机号失败'}), 400
        
    except Exception as e:
        return jsonify({'code': 1, 'msg': f'获取手机号失败: {str(e)}'}), 500
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            # 检查该手机号是否已被其他账号绑定
            cursor.execute('SELECT id FROM wx_user WHERE phone = %s AND id != %s', (phone_number, user_info['user_id']))
            if cursor.fetchone():
                return jsonify({'code': 1, 'msg': '该手机号已被其他账号绑定'}), 400
            
            cursor.execute(
                'UPDATE wx_user SET phone = %s WHERE id = %s',
                (phone_number, user_info['user_id'])
            )
            conn.commit()
            
            # 更新 Redis 中的用户信息
            user_info['phone'] = phone_number
            store_token(f'wx:{request.headers.get("Authorization", "").replace("Bearer ", "")}', user_info, expire=86400)
            
            return jsonify({'code': 0, 'msg': '绑定成功', 'data': {'phone': phone_number}})
    finally:
        conn.close()


@wx_bp.route('/forgot-password', methods=['POST'])
@login_rate_limit()
def forgot_password():
    """忘记密码 - 通过手机号+原密码验证后重置"""
    data = request.get_json()
    
    phone = data.get('phone', '').strip()
    old_password = data.get('old_password', '')
    new_password = data.get('new_password', '')
    
    if not phone or not old_password or not new_password:
        return jsonify({'code': 1, 'msg': '手机号、旧密码和新密码不能为空'}), 400
    
    if not re.match(r'^1\d{10}$', phone):
        return jsonify({'code': 1, 'msg': '手机号格式不正确'}), 400
    
    if len(new_password) < 6:
        return jsonify({'code': 1, 'msg': '新密码至少6位'}), 400
    
    client_ip = SecurityMiddleware.get_client_ip()
    user_agent = request.headers.get('User-Agent', '')[:500]
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute('''
                SELECT id, phone, password, salt, nick_name FROM wx_user WHERE phone = %s
            ''', (phone,))
            user = cursor.fetchone()
            
            if not user:
                record_wx_login_log(None, None, 'forgot_password', client_ip, user_agent, 0, '手机号未注册')
                return jsonify({'code': 1, 'msg': '该手机号未注册'}), 404
            
            salt = user['salt'] or ''
            hashed_old = hashlib.sha256(f"{old_password}{salt}".encode()).hexdigest()
            
            if hashed_old != user['password']:
                record_wx_login_log(user['id'], user.get('nick_name'), 'forgot_password', client_ip, user_agent, 0, '原密码错误')
                return jsonify({'code': 1, 'msg': '原密码错误'}), 400
            
            new_salt = str(uuid.uuid4())[:8]
            hashed_new = hashlib.sha256(f"{new_password}{new_salt}".encode()).hexdigest()
            
            cursor.execute(
                'UPDATE wx_user SET password = %s, salt = %s WHERE id = %s',
                (hashed_new, new_salt, user['id'])
            )
            conn.commit()
            
            record_wx_login_log(user['id'], user.get('nick_name'), 'forgot_password', client_ip, user_agent, 1, '密码重置成功')
            
            return jsonify({'code': 0, 'msg': '密码重置成功'})
    finally:
        conn.close()


@wx_bp.route('/images', methods=['GET'])
@require_wx_auth
def get_wx_images():
    """获取公开的图片分组及图片（小程序端）"""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            # 获取最多6个分组
            cursor.execute('SELECT id, group_name FROM file_group ORDER BY sort_order ASC, create_time DESC LIMIT 6')
            groups = cursor.fetchall()
            
            result = []
            for group in groups:
                # 获取该分组下的公开图片
                cursor.execute('''
                    SELECT id, file_name, file_type, file_size, file_path, thumb_path, is_image
                    FROM file_attachment 
                    WHERE group_id = %s AND is_public = 1 AND is_image = 1
                    ORDER BY create_time DESC
                ''', (group['id'],))
                files = cursor.fetchall()
                
                # 生成预签名URL
                for f in files:
                    try:
                        f['file_url'] = get_presigned_url(f['file_path'])
                        # 如果有缩略图，生成缩略图URL
                        if f.get('thumb_path'):
                            f['thumb_url'] = get_presigned_url(f['thumb_path'])
                        else:
                            f['thumb_url'] = f['file_url']  # 没有缩略图就用原图
                    except Exception:
                        f['file_url'] = ''
                        f['thumb_url'] = ''
                
                result.append({
                    'id': group['id'],
                    'group_name': group['group_name'],
                    'images': files
                })
            
            return jsonify({'code': 0, 'data': result})
    finally:
        conn.close()
