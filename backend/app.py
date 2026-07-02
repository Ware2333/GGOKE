from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS
from dotenv import load_dotenv
import os
import hashlib
import uuid
import pymysql.cursors
from minio import Minio
from utils.security import init_security

app_env = os.getenv('APP_ENV', 'development')
if app_env == 'production':
    load_dotenv(os.path.join(os.path.dirname(__file__), '.env.production'))
else:
    load_dotenv(os.path.join(os.path.dirname(__file__), '.env'))

def get_minio_client(app):
    """获取MinIO客户端"""
    return Minio(
        app.config['MINIO_CONFIG']['endpoint'],
        access_key=app.config['MINIO_CONFIG']['access_key'],
        secret_key=app.config['MINIO_CONFIG']['secret_key'],
        secure=app.config['MINIO_CONFIG']['secure']
    )

def init_minio_bucket(app):
    """初始化MinIO bucket"""
    try:
        client = get_minio_client(app)
        bucket = app.config['MINIO_CONFIG']['bucket']
        if not client.bucket_exists(bucket):
            client.make_bucket(bucket)
            print(f'MinIO bucket "{bucket}" created')
        else:
            print(f'MinIO bucket "{bucket}" already exists')
    except Exception as e:
        print(f'MinIO init error: {e}')

def init_default_admin(db_config):
    """检查并创建默认admin用户"""
    conn = pymysql.connect(**db_config)
    try:
        with conn.cursor() as cursor:
            # 检查admin用户是否存在
            cursor.execute('SELECT id FROM sys_user WHERE user_name = %s', ('admin',))
            if cursor.fetchone():
                print('Admin user already exists')
                return
            
            # 创建默认admin用户
            salt = uuid.uuid4().hex
            password_hash = hashlib.sha256(f"admin{salt}".encode()).hexdigest()
            
            cursor.execute(
                'INSERT INTO sys_user (user_name, password, salt) VALUES (%s, %s, %s)',
                ('admin', password_hash, salt)
            )
            conn.commit()
            print('Default admin user created (username: admin, password: admin)')
    finally:
        conn.close()

def init_default_menus(db_config):
    """检查并创建默认菜单数据"""
    conn = pymysql.connect(**db_config)
    try:
        with conn.cursor() as cursor:
            now = '2026-06-17 00:00:00'
            menus = [
                # (parent_id, menu_name, menu_type, path, component, icon, sort_order, permission, visible, status)
                (0, '首页', 0, '/dashboard', 'views/Dashboard.vue', '🏠', 0, None, 1, 1),
                (0, '系统管理', 0, '/system', None, '⚙️', 1, None, 1, 1),
                (2, '菜单管理', 1, '/menu', 'views/MenuManage.vue', '📋', 0, 'system:menu', 1, 1),
                (2, '用户管理', 1, '/user', 'views/UserManage.vue', '👤', 1, 'system:user', 1, 1),
                (2, '登录日志', 1, '/login-log', 'views/LoginLog.vue', '📝', 2, 'system:login-log', 1, 1),
                (0, '文件管理', 1, '/file', 'views/FileManage.vue', '📁', 2, 'system:file', 1, 1),
            ]
            
            for m in menus:
                # 检查菜单是否已存在（通过path判断）
                cursor.execute('SELECT id FROM sys_menu WHERE path = %s', (m[3],))
                if not cursor.fetchone():
                    cursor.execute('''
                        INSERT INTO sys_menu 
                        (parent_id, menu_name, menu_type, path, component, icon, 
                         sort_order, permission, visible, status, create_time, update_time)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ''', (*m, now, now))
            
            conn.commit()
            print('Default menus initialized')
    finally:
        conn.close()

def init_wx_user_table(db_config):
    """初始化微信小程序用户表"""
    conn = pymysql.connect(**db_config)
    try:
        with conn.cursor() as cursor:
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS `wx_user` (
                    `id` INT AUTO_INCREMENT PRIMARY KEY,
                    `openid` VARCHAR(100) NOT NULL UNIQUE COMMENT '微信openid',
                    `session_key` VARCHAR(100) DEFAULT NULL COMMENT '微信session_key',
                    `unionid` VARCHAR(100) DEFAULT NULL COMMENT '微信unionid',
                    `account` VARCHAR(100) DEFAULT NULL COMMENT '账号',
                    `password` VARCHAR(100) DEFAULT NULL COMMENT '密码哈希',
                    `salt` VARCHAR(20) DEFAULT NULL COMMENT '密码盐值',
                    `nick_name` VARCHAR(100) DEFAULT NULL COMMENT '昵称',
                    `avatar_url` VARCHAR(500) DEFAULT NULL COMMENT '头像',
                    `create_time` DATETIME DEFAULT CURRENT_TIMESTAMP,
                    `update_time` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    INDEX `idx_openid` (`openid`),
                    INDEX `idx_account` (`account`)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='微信小程序用户表'
            ''')
            conn.commit()
            
            # 检查并添加缺失的 account/password/salt 列
            with conn.cursor() as cursor:
                for col, definition in [('account', "VARCHAR(100) DEFAULT NULL COMMENT '账号'"),
                                         ('password', "VARCHAR(100) DEFAULT NULL COMMENT '密码哈希'"),
                                         ('salt', "VARCHAR(20) DEFAULT NULL COMMENT '密码盐值'")]:
                    cursor.execute('''
                        SELECT COUNT(*) as cnt FROM information_schema.COLUMNS 
                        WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'wx_user' AND COLUMN_NAME = %s
                    ''', (db_config['database'], col))
                    if cursor.fetchone()['cnt'] == 0:
                        cursor.execute(f'ALTER TABLE wx_user ADD COLUMN `{col}` {definition}')
                        print(f'Added {col} column to wx_user')
            
            conn.commit()
            print('wx_user table initialized')
    finally:
        conn.close()

def init_file_tables(db_config):
    """初始化文件相关表"""
    conn = pymysql.connect(**db_config)
    try:
        with conn.cursor() as cursor:
            # 文件分组表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS `file_group` (
                    `id` INT AUTO_INCREMENT PRIMARY KEY,
                    `group_name` VARCHAR(100) NOT NULL COMMENT '分组名称',
                    `sort_order` INT DEFAULT 0 COMMENT '排序',
                    `create_time` DATETIME DEFAULT CURRENT_TIMESTAMP,
                    `update_time` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='文件分组表'
            ''')
            
            # 附件表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS `file_attachment` (
                    `id` INT AUTO_INCREMENT PRIMARY KEY,
                    `group_id` INT DEFAULT NULL COMMENT '分组ID',
                    `file_name` VARCHAR(255) NOT NULL COMMENT '文件名',
                    `file_type` VARCHAR(50) DEFAULT NULL COMMENT '文件类型',
                    `file_size` BIGINT DEFAULT 0 COMMENT '文件大小(字节)',
                    `file_path` VARCHAR(500) NOT NULL COMMENT 'MinIO存储路径',
                    `is_image` TINYINT DEFAULT 0 COMMENT '是否图片 1是 0否',
                    `create_time` DATETIME DEFAULT CURRENT_TIMESTAMP,
                    `update_time` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    INDEX `idx_group_id` (`group_id`)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='附件表'
            ''')
            
            # 如果file_url列存在，删除它
            cursor.execute('''
                SELECT COUNT(*) as cnt FROM information_schema.COLUMNS 
                WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'file_attachment' AND COLUMN_NAME = 'file_url'
            ''', (db_config['database'],))
            if cursor.fetchone()['cnt'] > 0:
                cursor.execute('ALTER TABLE file_attachment DROP COLUMN file_url')
                print('Dropped file_url column from file_attachment')
            
            # 如果is_public列不存在，添加它
            cursor.execute('''
                SELECT COUNT(*) as cnt FROM information_schema.COLUMNS 
                WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'file_attachment' AND COLUMN_NAME = 'is_public'
            ''', (db_config['database'],))
            if cursor.fetchone()['cnt'] == 0:
                cursor.execute('ALTER TABLE file_attachment ADD COLUMN is_public TINYINT DEFAULT 1 COMMENT "是否公开 1公开 0仅自己可见"')
                print('Added is_public column to file_attachment')
            
            # 如果thumb_path列不存在，添加它
            cursor.execute('''
                SELECT COUNT(*) as cnt FROM information_schema.COLUMNS 
                WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'file_attachment' AND COLUMN_NAME = 'thumb_path'
            ''', (db_config['database'],))
            if cursor.fetchone()['cnt'] == 0:
                cursor.execute('ALTER TABLE file_attachment ADD COLUMN thumb_path VARCHAR(500) DEFAULT NULL COMMENT "缩略图存储路径"')
                print('Added thumb_path column to file_attachment')
            
            conn.commit()
            print('File tables initialized')
    finally:
        conn.close()

def init_login_log_table(db_config):
    """初始化登录日志表"""
    conn = pymysql.connect(**db_config)
    try:
        with conn.cursor() as cursor:
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS `login_log` (
                    `id` INT AUTO_INCREMENT PRIMARY KEY,
                    `user_type` VARCHAR(20) NOT NULL COMMENT '用户类型: admin/wx_user',
                    `user_id` INT DEFAULT NULL COMMENT '用户ID',
                    `user_name` VARCHAR(100) DEFAULT NULL COMMENT '用户名/昵称',
                    `login_type` VARCHAR(20) DEFAULT NULL COMMENT '登录方式: password/wx_code/phone',
                    `ip` VARCHAR(50) DEFAULT NULL COMMENT '登录IP',
                    `user_agent` VARCHAR(500) DEFAULT NULL COMMENT 'User-Agent',
                    `status` TINYINT DEFAULT 1 COMMENT '登录状态: 1成功 0失败',
                    `message` VARCHAR(255) DEFAULT NULL COMMENT '登录信息',
                    `create_time` DATETIME DEFAULT CURRENT_TIMESTAMP,
                    INDEX `idx_user_type` (`user_type`),
                    INDEX `idx_create_time` (`create_time`)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='登录日志表'
            ''')
            conn.commit()
            print('login_log table initialized')
    finally:
        conn.close()

def create_app():
    app = Flask(__name__)
    
    # CORS - 限制允许的域名
    allowed_origins = os.getenv('ALLOWED_ORIGINS', '*').split(',')
    CORS(app, origins=allowed_origins, supports_credentials=True)
    
    # 初始化安全中间件
    init_security(app)
    
    # Config
    app.config['JWT_SECRET_KEY'] = os.getenv('JWT_SECRET_KEY', 'default-secret')
    app.config['DB_CONFIG'] = {
        'host': os.getenv('DB_HOST', 'localhost'),
        'port': int(os.getenv('DB_PORT', 3306)),
        'user': os.getenv('DB_USER', 'root'),
        'password': os.getenv('DB_PASSWORD', ''),
        'database': os.getenv('DB_NAME', 'ggoke'),
        'charset': 'utf8mb4',
        'cursorclass': pymysql.cursors.DictCursor
    }
    app.config['REDIS_CONFIG'] = {
        'host': os.getenv('REDIS_HOST', 'localhost'),
        'port': int(os.getenv('REDIS_PORT', 6379)),
        'password': os.getenv('REDIS_PASSWORD', ''),
        'db': int(os.getenv('REDIS_DB', 0))
    }
    app.config['MINIO_CONFIG'] = {
        'endpoint': os.getenv('MINIO_ENDPOINT', 'localhost:9000'),
        'public_endpoint': os.getenv('MINIO_PUBLIC_ENDPOINT', 'localhost:9000'),
        'access_key': os.getenv('MINIO_ACCESS_KEY', ''),
        'secret_key': os.getenv('MINIO_SECRET_KEY', ''),
        'bucket': os.getenv('MINIO_BUCKET', 'files'),
        'secure': os.getenv('MINIO_SECURE', 'false').lower() == 'true'
    }
    
    # Register blueprints
    from routes.auth import auth_bp
    from routes.menu import menu_bp
    from routes.user import user_bp
    from routes.file import file_bp
    from routes.wx import wx_bp
    from routes.wx_admin import wx_admin_bp
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(menu_bp, url_prefix='/api/menu')
    app.register_blueprint(user_bp, url_prefix='/api/user')
    app.register_blueprint(file_bp, url_prefix='/api/file')
    app.register_blueprint(wx_bp, url_prefix='/api/wx')
    app.register_blueprint(wx_admin_bp, url_prefix='/api/wx-admin')
    
    # 背景图片API - 动态扫描public/background目录
    BG_DIR = os.path.join(os.path.dirname(__file__), '..', 'frontend', 'public', 'background')
    
    @app.route('/api/bg-images', methods=['GET'])
    def get_bg_images():
        """返回背景图片文件名列表"""
        if not os.path.isdir(BG_DIR):
            return jsonify({'code': 0, 'data': []})
        exts = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.JPG', '.JPEG', '.PNG', '.GIF', '.WEBP'}
        files = [f for f in os.listdir(BG_DIR) if os.path.splitext(f)[1] in exts]
        return jsonify({'code': 0, 'data': files})
    
    @app.route('/api/bg-images/<filename>', methods=['GET'])
    def serve_bg_image(filename):
        """提供背景图片文件"""
        return send_from_directory(BG_DIR, filename)
    
    # Initialize default data
    init_default_admin(app.config['DB_CONFIG'])
    init_default_menus(app.config['DB_CONFIG'])
    init_wx_user_table(app.config['DB_CONFIG'])
    init_file_tables(app.config['DB_CONFIG'])
    init_login_log_table(app.config['DB_CONFIG'])
    init_minio_bucket(app)
    
    return app

if __name__ == '__main__':
    import ssl
    app = create_app()
    
    cert_path = os.getenv('SSL_CERT_PATH', '')
    key_path = os.getenv('SSL_KEY_PATH', '')
    
    if cert_path and key_path and os.path.exists(cert_path) and os.path.exists(key_path):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert_path, key_path)
        app.run(host='0.0.0.0', port=5000, debug=True, ssl_context=context)
        print('Server running with HTTPS on port 5000')
    else:
        app.run(host='0.0.0.0', port=5000, debug=True)
        print('Server running with HTTP on port 5000 (no SSL cert found)')
