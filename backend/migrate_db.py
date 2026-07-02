import pymysql
import sys

def migrate_database():
    """修改 wx_user 表结构，添加手机号登录相关字段"""
    try:
        conn = pymysql.connect(
            host='60.205.243.119',
            port=3306,
            user='root',
            password='WhaleFall0.0',
            database='ggoke',
            charset='utf8mb4'
        )
        
        with conn.cursor() as cursor:
            # 添加 phone 字段
            try:
                cursor.execute('''
                    ALTER TABLE wx_user 
                    ADD COLUMN phone VARCHAR(20) NULL COMMENT '手机号'
                ''')
                print('✓ 添加 phone 字段成功')
            except pymysql.err.OperationalError as e:
                if 'Duplicate column name' in str(e):
                    print('○ phone 字段已存在')
                else:
                    raise
            
            # 添加 password 字段
            try:
                cursor.execute('''
                    ALTER TABLE wx_user 
                    ADD COLUMN password VARCHAR(255) NULL COMMENT '密码哈希'
                ''')
                print('✓ 添加 password 字段成功')
            except pymysql.err.OperationalError as e:
                if 'Duplicate column name' in str(e):
                    print('○ password 字段已存在')
                else:
                    raise
            
            # 添加 salt 字段
            try:
                cursor.execute('''
                    ALTER TABLE wx_user 
                    ADD COLUMN salt VARCHAR(50) NULL COMMENT '密码盐值'
                ''')
                print('✓ 添加 salt 字段成功')
            except pymysql.err.OperationalError as e:
                if 'Duplicate column name' in str(e):
                    print('○ salt 字段已存在')
                else:
                    raise
            
            # 添加 phone 唯一索引
            try:
                cursor.execute('''
                    ALTER TABLE wx_user 
                    ADD UNIQUE INDEX idx_phone (phone)
                ''')
                print('✓ 添加 phone 唯一索引成功')
            except pymysql.err.OperationalError as e:
                if 'Duplicate key name' in str(e):
                    print('○ idx_phone 索引已存在')
                else:
                    raise
        
        conn.commit()
        print('\n✓ 数据库迁移完成！')
        
    except Exception as e:
        print(f'\n✗ 迁移失败: {e}')
        sys.exit(1)
    finally:
        if 'conn' in locals():
            conn.close()

if __name__ == '__main__':
    migrate_database()
