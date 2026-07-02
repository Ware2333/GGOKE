import pymysql

def fix_openid_field():
    """修改 openid 字段允许为 NULL"""
    conn = pymysql.connect(
        host='60.205.243.119',
        port=3306,
        user='root',
        password='WhaleFall0.0',
        database='ggoke',
        charset='utf8mb4'
    )
    
    with conn.cursor() as cursor:
        # 修改 openid 字段允许为 NULL
        cursor.execute('''
            ALTER TABLE wx_user 
            MODIFY COLUMN openid VARCHAR(100) NULL COMMENT '微信openid'
        ''')
        print('✓ 修改 openid 字段为 NULL 成功')
    
    conn.commit()
    print('\n✓ 数据库修复完成！')
    conn.close()

if __name__ == '__main__':
    fix_openid_field()
