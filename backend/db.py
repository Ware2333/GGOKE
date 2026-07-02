import pymysql
from flask import current_app

def get_db_connection():
    """Get database connection"""
    config = current_app.config['DB_CONFIG']
    return pymysql.connect(**config)
