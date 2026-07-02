from flask import Blueprint, request, jsonify
from db import get_db_connection
from utils.cache import verify_token as redis_verify_token
from datetime import datetime
from utils.security import api_rate_limit

menu_bp = Blueprint('menu', __name__)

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

@menu_bp.route('/list', methods=['GET'])
@require_auth
@api_rate_limit()
def get_menu_list():
    """获取菜单列表（分页，按树形顺序）"""
    page = request.args.get('page', 1, type=int)
    page_size = request.args.get('page_size', 10, type=int)
    keyword = request.args.get('keyword', '', type=str)
    
    offset = (page - 1) * page_size
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            if keyword:
                cursor.execute(
                    'SELECT COUNT(*) as total FROM sys_menu WHERE menu_name LIKE %s',
                    (f'%{keyword}%',)
                )
            else:
                cursor.execute('SELECT COUNT(*) as total FROM sys_menu')
            total = cursor.fetchone()['total']
            
            # 获取所有菜单，按 parent_id, sort_order 排序后构建递归树形顺序
            if keyword:
                cursor.execute('''
                    SELECT id, parent_id, menu_name, menu_type, path, component, 
                           icon, sort_order, permission, visible, status, 
                           create_time, update_time 
                    FROM sys_menu 
                    WHERE menu_name LIKE %s
                    ORDER BY parent_id, sort_order
                ''', (f'%{keyword}%',))
            else:
                cursor.execute('''
                    SELECT id, parent_id, menu_name, menu_type, path, component, 
                           icon, sort_order, permission, visible, status, 
                           create_time, update_time 
                    FROM sys_menu 
                    ORDER BY parent_id, sort_order
                ''')
            
            all_menus = cursor.fetchall()
            
            # 构建递归树形顺序的扁平列表
            def flatten_tree(items, parent_id=0):
                result = []
                for item in items:
                    if item['parent_id'] == parent_id:
                        result.append(item)
                        result.extend(flatten_tree(items, item['id']))
                return result
            
            ordered_menus = flatten_tree(all_menus)
            
            # 应用分页
            menus = ordered_menus[offset:offset + page_size]
            
            for m in menus:
                m['create_time'] = m['create_time'].strftime('%Y-%m-%d %H:%M:%S') if m['create_time'] else None
                m['update_time'] = m['update_time'].strftime('%Y-%m-%d %H:%M:%S') if m['update_time'] else None
            
            return jsonify({
                'code': 0,
                'data': {
                    'list': menus,
                    'total': total,
                    'page': page,
                    'page_size': page_size
                }
            })
    finally:
        conn.close()

@menu_bp.route('/tree', methods=['GET'])
@require_auth
@api_rate_limit()
def get_menu_tree():
    """获取菜单树结构"""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute('''
                SELECT id, parent_id, menu_name, menu_type, path, component, 
                       icon, sort_order, permission, visible, status 
                FROM sys_menu 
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

@menu_bp.route('/<int:menu_id>', methods=['GET'])
@require_auth
@api_rate_limit()
def get_menu(menu_id):
    """获取单个菜单详情"""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute('''
                SELECT id, parent_id, menu_name, menu_type, path, component, 
                       icon, sort_order, permission, visible, status, 
                       create_time, update_time 
                FROM sys_menu WHERE id = %s
            ''', (menu_id,))
            menu = cursor.fetchone()
            if not menu:
                return jsonify({'code': 1, 'msg': '菜单不存在'}), 404
            
            menu['create_time'] = menu['create_time'].strftime('%Y-%m-%d %H:%M:%S') if menu['create_time'] else None
            menu['update_time'] = menu['update_time'].strftime('%Y-%m-%d %H:%M:%S') if menu['update_time'] else None
            
            return jsonify({'code': 0, 'data': menu})
    finally:
        conn.close()

@menu_bp.route('', methods=['POST'])
@require_auth
@api_rate_limit()
def create_menu():
    """创建菜单"""
    data = request.get_json()
    
    required = ['menu_name', 'menu_type']
    for field in required:
        if field not in data:
            return jsonify({'code': 1, 'msg': f'缺少必填字段: {field}'}), 400
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute('''
                INSERT INTO sys_menu 
                (parent_id, menu_name, menu_type, path, component, icon, 
                 sort_order, permission, visible, status, create_time, update_time)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ''', (
                data.get('parent_id', 0),
                data['menu_name'],
                data['menu_type'],
                data.get('path'),
                data.get('component'),
                data.get('icon'),
                data.get('sort_order', 0),
                data.get('permission'),
                data.get('visible', 1),
                data.get('status', 1),
                datetime.now(),
                datetime.now()
            ))
            conn.commit()
            
            return jsonify({'code': 0, 'msg': '创建成功', 'data': {'id': cursor.lastrowid}})
    finally:
        conn.close()

@menu_bp.route('/<int:menu_id>', methods=['PUT'])
@require_auth
@api_rate_limit()
def update_menu(menu_id):
    """更新菜单"""
    data = request.get_json()
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute('SELECT id FROM sys_menu WHERE id = %s', (menu_id,))
            if not cursor.fetchone():
                return jsonify({'code': 1, 'msg': '菜单不存在'}), 404
            
            cursor.execute('''
                UPDATE sys_menu SET 
                    parent_id = %s, menu_name = %s, menu_type = %s, 
                    path = %s, component = %s, icon = %s, 
                    sort_order = %s, permission = %s, 
                    visible = %s, status = %s, update_time = %s
                WHERE id = %s
            ''', (
                data.get('parent_id', 0),
                data.get('menu_name'),
                data.get('menu_type'),
                data.get('path'),
                data.get('component'),
                data.get('icon'),
                data.get('sort_order', 0),
                data.get('permission'),
                data.get('visible', 1),
                data.get('status', 1),
                datetime.now(),
                menu_id
            ))
            conn.commit()
            
            return jsonify({'code': 0, 'msg': '更新成功'})
    finally:
        conn.close()

@menu_bp.route('/<int:menu_id>', methods=['DELETE'])
@require_auth
@api_rate_limit()
def delete_menu(menu_id):
    """删除菜单"""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute('SELECT id FROM sys_menu WHERE parent_id = %s', (menu_id,))
            if cursor.fetchone():
                return jsonify({'code': 1, 'msg': '存在子菜单，无法删除'}), 400
            
            cursor.execute('DELETE FROM sys_menu WHERE id = %s', (menu_id,))
            conn.commit()
            
            if cursor.rowcount == 0:
                return jsonify({'code': 1, 'msg': '菜单不存在'}), 404
            
            return jsonify({'code': 0, 'msg': '删除成功'})
    finally:
        conn.close()
