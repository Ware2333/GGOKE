import os
import uuid
from flask import Blueprint, request, jsonify, current_app
from db import get_db_connection
from utils.cache import verify_token as redis_verify_token
from minio import Minio
from datetime import timedelta
from datetime import datetime as dt
from utils.security import api_rate_limit, validate_request_data, SecurityMiddleware
from PIL import Image
import io

file_bp = Blueprint('file', __name__)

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

def generate_thumbnail(file_stream, max_size=800):
    """
    生成缩略图
    :param file_stream: 图片文件流
    :param max_size: 缩略图最大尺寸（宽或高）
    :return: 缩略图的字节流
    """
    try:
        # 打开图片
        img = Image.open(file_stream)
        
        # 如果是动画GIF，只取第一帧
        if hasattr(img, 'is_animated') and img.is_animated:
            img.seek(0)
        
        # 转换为RGB（如果是RGBA或其他模式）
        if img.mode in ('RGBA', 'P'):
            img = img.convert('RGB')
        
        # 计算缩略图尺寸
        width, height = img.size
        if width <= max_size and height <= max_size:
            # 图片已经足够小，不需要缩放
            return None
        
        ratio = min(max_size / width, max_size / height)
        new_size = (int(width * ratio), int(height * ratio))
        
        # 生成缩略图
        img.thumbnail(new_size, Image.Resampling.LANCZOS)
        
        # 保存到字节流
        output = io.BytesIO()
        img.save(output, format='JPEG', quality=85, optimize=True)
        output.seek(0)
        
        return output
    except Exception as e:
        print(f'Generate thumbnail error: {e}')
        return None

IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.svg'}

# ==================== 分组管理 ====================

@file_bp.route('/group/list', methods=['GET'])
@require_auth
@api_rate_limit()
def get_group_list():
    """获取分组列表"""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute('''
                SELECT g.*, COUNT(a.id) as file_count 
                FROM file_group g 
                LEFT JOIN file_attachment a ON g.id = a.group_id 
                GROUP BY g.id 
                ORDER BY g.sort_order, g.id
            ''')
            groups = cursor.fetchall()
            for g in groups:
                g['create_time'] = g['create_time'].strftime('%Y-%m-%d %H:%M:%S') if g['create_time'] else None
            return jsonify({'code': 0, 'data': groups})
    finally:
        conn.close()

@file_bp.route('/group', methods=['POST'])
@require_auth
@api_rate_limit()
def create_group():
    """创建分组"""
    data = request.get_json()
    if not data.get('group_name'):
        return jsonify({'code': 1, 'msg': '分组名称不能为空'}), 400
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute('INSERT INTO file_group (group_name, sort_order) VALUES (%s, %s)',
                         (data['group_name'], data.get('sort_order', 0)))
            conn.commit()
            return jsonify({'code': 0, 'msg': '创建成功', 'data': {'id': cursor.lastrowid}})
    finally:
        conn.close()

@file_bp.route('/group/<int:group_id>', methods=['PUT'])
@require_auth
@api_rate_limit()
def update_group(group_id):
    """更新分组"""
    data = request.get_json()
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute('SELECT id FROM file_group WHERE id = %s', (group_id,))
            if not cursor.fetchone():
                return jsonify({'code': 1, 'msg': '分组不存在'}), 404
            
            updates = []
            params = []
            if 'group_name' in data:
                updates.append('group_name = %s')
                params.append(data['group_name'])
            if 'sort_order' in data:
                updates.append('sort_order = %s')
                params.append(data['sort_order'])
            
            if updates:
                params.append(group_id)
                cursor.execute(f'UPDATE file_group SET {", ".join(updates)} WHERE id = %s', params)
                conn.commit()
            
            return jsonify({'code': 0, 'msg': '更新成功'})
    finally:
        conn.close()

@file_bp.route('/group/<int:group_id>', methods=['DELETE'])
@require_auth
@api_rate_limit()
def delete_group(group_id):
    """删除分组（同时删除分组下的文件）"""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            # 获取分组下的所有文件
            cursor.execute('SELECT id, file_path FROM file_attachment WHERE group_id = %s', (group_id,))
            files = cursor.fetchall()
            
            # 删除MinIO中的文件
            minio_client = get_minio()
            bucket = current_app.config['MINIO_CONFIG']['bucket']
            for f in files:
                try:
                    minio_client.remove_object(bucket, f['file_path'])
                except Exception as e:
                    print(f'Delete minio object error: {e}')
            
            # 删除数据库记录
            cursor.execute('DELETE FROM file_attachment WHERE group_id = %s', (group_id,))
            cursor.execute('DELETE FROM file_group WHERE id = %s', (group_id,))
            conn.commit()
            
            return jsonify({'code': 0, 'msg': '删除成功'})
    finally:
        conn.close()

# ==================== 文件管理 ====================

@file_bp.route('/upload', methods=['POST'])
@require_auth
@api_rate_limit()
def upload_files():
    """批量上传文件"""
    if 'files' not in request.files:
        return jsonify({'code': 1, 'msg': '未选择文件'}), 400
    
    files = request.files.getlist('files')
    group_id = request.form.get('group_id', type=int)
    
    if not files:
        return jsonify({'code': 1, 'msg': '未选择文件'}), 400
    
    minio_client = get_minio()
    bucket = current_app.config['MINIO_CONFIG']['bucket']
    conn = get_db_connection()
    
    uploaded = []
    try:
        with conn.cursor() as cursor:
            for file in files:
                if not file.filename:
                    continue
                
                # 生成唯一文件名
                ext = os.path.splitext(file.filename)[1].lower()
                file_name = file.filename
                file_type = file.content_type or ''
                
                # 获取文件大小
                file.seek(0, 2)
                file_size = file.tell()
                file.seek(0)
                
                is_image = 1 if ext in IMAGE_EXTENSIONS else 0
                
                # MinIO存储路径
                object_name = f"{uuid.uuid4().hex}{ext}"
                
                # 上传到MinIO
                file.seek(0)
                minio_client.put_object(bucket, object_name, file, file_size, content_type=file_type)
                
                # 如果是图片，生成缩略图
                thumb_path = None
                if is_image:
                    file.seek(0)
                    thumb_stream = generate_thumbnail(file, max_size=800)
                    if thumb_stream:
                        thumb_name = f"thumb_{uuid.uuid4().hex}.jpg"
                        thumb_size = thumb_stream.getbuffer().nbytes
                        minio_client.put_object(bucket, thumb_name, thumb_stream, thumb_size, content_type='image/jpeg')
                        thumb_path = thumb_name
                
                # 保存到数据库（不存储URL，动态生成）
                cursor.execute('''
                    INSERT INTO file_attachment (group_id, file_name, file_type, file_size, file_path, is_image, thumb_path)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                ''', (group_id, file_name, file_type, file_size, object_name, is_image, thumb_path))
                
                uploaded.append({
                    'id': cursor.lastrowid,
                    'file_name': file_name
                })
            
            conn.commit()
            return jsonify({'code': 0, 'msg': f'成功上传{len(uploaded)}个文件', 'data': uploaded})
    except Exception as e:
        conn.rollback()
        return jsonify({'code': 1, 'msg': f'上传失败: {str(e)}'}), 500
    finally:
        conn.close()

@file_bp.route('/list', methods=['GET'])
@require_auth
@api_rate_limit()
def get_file_list():
    """获取文件列表（分页）"""
    page = request.args.get('page', 1, type=int)
    page_size = request.args.get('page_size', 20, type=int)
    group_id = request.args.get('group_id', type=int)
    keyword = request.args.get('keyword', '', type=str)
    is_image = request.args.get('is_image', type=int)
    
    offset = (page - 1) * page_size
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            conditions = []
            params = []
            
            if group_id is not None:
                conditions.append('group_id = %s')
                params.append(group_id)
            if keyword:
                conditions.append('file_name LIKE %s')
                params.append(f'%{keyword}%')
            if is_image is not None:
                conditions.append('is_image = %s')
                params.append(is_image)
            
            where_sql = 'WHERE ' + ' AND '.join(conditions) if conditions else ''
            
            cursor.execute(f'SELECT COUNT(*) as total FROM file_attachment {where_sql}', params)
            total = cursor.fetchone()['total']
            
            cursor.execute(f'''
                SELECT a.*, g.group_name 
                FROM file_attachment a 
                LEFT JOIN file_group g ON a.group_id = g.id 
                {where_sql}
                ORDER BY a.id DESC 
                LIMIT %s OFFSET %s
            ''', (*params, page_size, offset))
            
            files = cursor.fetchall()
            for f in files:
                f['create_time'] = f['create_time'].strftime('%Y-%m-%d %H:%M:%S') if f['create_time'] else None
                # 生成预签名URL
                try:
                    f['file_url'] = get_presigned_url(f['file_path'])
                    # 如果有缩略图，生成缩略图URL
                    if f.get('thumb_path'):
                        f['thumb_url'] = get_presigned_url(f['thumb_path'])
                    else:
                        f['thumb_url'] = f['file_url']  # 没有缩略图就用原图
                except Exception as e:
                    print(f'Generate presigned url error: {e}')
                    f['file_url'] = ''
                    f['thumb_url'] = ''
            
            return jsonify({
                'code': 0,
                'data': {
                    'list': files,
                    'total': total,
                    'page': page,
                    'page_size': page_size
                }
            })
    finally:
        conn.close()

@file_bp.route('/<int:file_id>/visibility', methods=['PUT'])
@require_auth
@api_rate_limit()
def toggle_visibility(file_id):
    """切换文件可见性"""
    data = request.get_json()
    is_public = data.get('is_public')
    if is_public is None:
        return jsonify({'code': 1, 'msg': '缺少is_public参数'}), 400
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute('SELECT id FROM file_attachment WHERE id = %s', (file_id,))
            if not cursor.fetchone():
                return jsonify({'code': 1, 'msg': '文件不存在'}), 404
            
            cursor.execute('UPDATE file_attachment SET is_public = %s WHERE id = %s', (is_public, file_id))
            conn.commit()
            return jsonify({'code': 0, 'msg': '更新成功'})
    finally:
        conn.close()

@file_bp.route('/<int:file_id>', methods=['DELETE'])
@require_auth
@api_rate_limit()
def delete_file(file_id):
    """删除文件"""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute('SELECT file_path FROM file_attachment WHERE id = %s', (file_id,))
            file = cursor.fetchone()
            if not file:
                return jsonify({'code': 1, 'msg': '文件不存在'}), 404
            
            # 删除MinIO中的文件
            minio_client = get_minio()
            bucket = current_app.config['MINIO_CONFIG']['bucket']
            try:
                minio_client.remove_object(bucket, file['file_path'])
            except Exception as e:
                print(f'Delete minio object error: {e}')
            
            # 删除数据库记录
            cursor.execute('DELETE FROM file_attachment WHERE id = %s', (file_id,))
            conn.commit()
            
            return jsonify({'code': 0, 'msg': '删除成功'})
    finally:
        conn.close()

@file_bp.route('/move', methods=['PUT'])
@require_auth
@api_rate_limit()
def move_file():
    """移动文件到分组"""
    data = request.get_json()
    file_ids = data.get('file_ids', [])
    group_id = data.get('group_id')
    
    if not file_ids:
        return jsonify({'code': 1, 'msg': '未选择文件'}), 400
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            placeholders = ','.join(['%s'] * len(file_ids))
            cursor.execute(f'UPDATE file_attachment SET group_id = %s WHERE id IN ({placeholders})',
                         [group_id, *file_ids])
            conn.commit()
            return jsonify({'code': 0, 'msg': '移动成功'})
    finally:
        conn.close()

# ==================== 首页图片概览 ====================

@file_bp.route('/dashboard/overview', methods=['GET'])
@require_auth
@api_rate_limit()
def get_dashboard_overview():
    """获取首页图片概览（按分组展示，最多6组，每组图片轮播）"""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            # 获取前6个有图片的分组
            cursor.execute('''
                SELECT g.id, g.group_name, COUNT(a.id) as image_count
                FROM file_group g
                INNER JOIN file_attachment a ON g.id = a.group_id
                WHERE a.is_image = 1
                GROUP BY g.id
                ORDER BY g.sort_order, g.id
                LIMIT 6
            ''')
            groups = cursor.fetchall()
            
            result = []
            for group in groups:
                # 获取该分组下的所有图片
                cursor.execute('''
                    SELECT id, file_name, file_path, thumb_path
                    FROM file_attachment 
                    WHERE group_id = %s AND is_image = 1
                    ORDER BY id DESC
                ''', (group['id'],))
                images = cursor.fetchall()
                
                # 生成预签名URL
                for img in images:
                    try:
                        img['file_url'] = get_presigned_url(img['file_path'])
                        # 如果有缩略图，生成缩略图URL
                        if img.get('thumb_path'):
                            img['thumb_url'] = get_presigned_url(img['thumb_path'])
                        else:
                            img['thumb_url'] = img['file_url']  # 没有缩略图就用原图
                    except Exception as e:
                        print(f'Generate presigned url error: {e}')
                        img['file_url'] = ''
                        img['thumb_url'] = ''
                    img.pop('file_path', None)
                    img.pop('thumb_path', None)
                
                result.append({
                    'group_id': group['id'],
                    'group_name': group['group_name'],
                    'image_count': group['image_count'],
                    'images': images
                })
            
            return jsonify({'code': 0, 'data': result})
    finally:
        conn.close()
