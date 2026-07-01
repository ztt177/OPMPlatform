import os
import sys
import pymysql
from config import Config

MYSQL_HOST = Config.MYSQL_HOST
MYSQL_PORT = Config.MYSQL_PORT
MYSQL_USER = Config.MYSQL_USER
MYSQL_PASSWORD = Config.MYSQL_PASSWORD

def get_connection(db_name=None):
    return pymysql.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        database=db_name,
        charset='utf8mb4'
    )

def main():
    print("=== 修复 schedule_system 数据库表 ===")
    
    conn = get_connection('schedule_system')
    cursor = conn.cursor()
    
    kafka_field_meta_sql = """
    CREATE TABLE IF NOT EXISTS kafka_field_meta (
        id INT AUTO_INCREMENT PRIMARY KEY,
        kafka_field VARCHAR(100) NOT NULL UNIQUE,
        label_cn VARCHAR(100),
        es_field VARCHAR(100),
        db_cn VARCHAR(100),
        sort_order INT DEFAULT 0,
        is_enabled TINYINT DEFAULT 1,
        remark TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Kafka字段元数据表';
    """
    
    kafka_field_dict_sql = """
    CREATE TABLE IF NOT EXISTS kafka_field_dict (
        id INT AUTO_INCREMENT PRIMARY KEY,
        kafka_field VARCHAR(100) NOT NULL,
        dict_key VARCHAR(200) NOT NULL,
        dict_value VARCHAR(500) NOT NULL,
        sort_order INT DEFAULT 0,
        is_enabled TINYINT DEFAULT 1,
        remark TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        UNIQUE KEY uk_field_key (kafka_field, dict_key)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Kafka字段通用字典表';
    """
    
    kafka_field_cache_sql = """
    CREATE TABLE IF NOT EXISTS kafka_field_cache (
        id INT AUTO_INCREMENT PRIMARY KEY,
        field_name VARCHAR(100) NOT NULL,
        field_value VARCHAR(500),
        field_label VARCHAR(200),
        is_fixed TINYINT DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Kafka字段缓存表';
    """
    
    tables = [
        ('kafka_field_meta', kafka_field_meta_sql),
        ('kafka_field_dict', kafka_field_dict_sql),
        ('kafka_field_cache', kafka_field_cache_sql),
    ]
    
    for table_name, sql in tables:
        try:
            cursor.execute(sql)
            print(f"  OK 创建表: {table_name}")
        except Exception as e:
            print(f"  ERR 创建表失败 {table_name}: {str(e)[:50]}")
    
    conn.commit()
    
    cursor.execute("SHOW TABLES")
    tables = [t[0] for t in cursor.fetchall()]
    print(f"\n  schedule_system tables: {tables}")
    
    conn.close()
    
    print("\n=== 修复 knowledge_base 数据库表 ===")
    
    conn = get_connection('knowledge_base')
    cursor = conn.cursor()
    
    add_is_fixed_sql = """
    ALTER TABLE kafka_field_cache ADD COLUMN IF NOT EXISTS is_fixed TINYINT DEFAULT 0;
    """
    
    try:
        cursor.execute(add_is_fixed_sql)
        print("  OK 添加 is_fixed 字段")
    except Exception as e:
        print(f"  - {str(e)[:50]}")
    
    conn.commit()
    conn.close()
    
    print("\n=== 数据库修复完成 ===")

if __name__ == '__main__':
    main()
