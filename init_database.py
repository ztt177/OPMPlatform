import os
import sys
import pymysql
import csv
from config import Config

MYSQL_HOST = Config.MYSQL_HOST
MYSQL_PORT = Config.MYSQL_PORT
MYSQL_USER = Config.MYSQL_USER
MYSQL_PASSWORD = Config.MYSQL_PASSWORD

sys.stdout.reconfigure(encoding='utf-8')

def get_connection(db_name=None):
    return pymysql.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        database=db_name,
        charset='utf8mb4',
        cursorclass=pymysql.cursors.DictCursor
    )

def execute_sql(cursor, sql):
    sql = sql.strip()
    if not sql or sql.startswith('--'):
        return True
    try:
        cursor.execute(sql)
        return True
    except pymysql.Error as e:
        if 'Duplicate entry' in str(e) or 'already exists' in str(e):
            return True
        return False

def execute_sql_file(cursor, filepath):
    print(f"  执行: {os.path.basename(filepath)}")
    with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
        content = f.read()
    
    statements = []
    current = []
    in_comment = False
    in_string = False
    
    for line in content.split('\n'):
        if line.strip().startswith('--'):
            continue
        if '/*' in line:
            in_comment = True
        if in_comment:
            if '*/' in line:
                in_comment = False
            continue
        
        processed = []
        i = 0
        while i < len(line):
            if line[i] == "'" and (i == 0 or line[i-1] != '\\'):
                in_string = not in_string
            if line[i] == ';' and not in_string:
                current.append(line[:i])
                statements.append(''.join(current))
                current = []
                i += 1
                continue
            processed.append(line[i])
            i += 1
        if processed:
            current.append(''.join(processed))
    
    success = 0
    fail = 0
    for sql in statements:
        if execute_sql(cursor, sql):
            success += 1
        else:
            fail += 1
    
    print(f"    成功: {success}, 失败: {fail}")

def check_db(db_name):
    print(f"\n=== 检查数据库: {db_name} ===")
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{db_name}` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        cursor.execute(f"USE `{db_name}`")
        cursor.execute("SHOW TABLES")
        tables = [t[f'Tables_in_{db_name}'] for t in cursor.fetchall()]
        print(f"  现有表: {tables if tables else '无'}")
        conn.close()
        return True
    except Exception as e:
        print(f"  [ERROR] {e}")
        return False

def create_table(cursor, table_name, create_sql):
    print(f"    创建表: {table_name}")
    try:
        cursor.execute(create_sql)
        print(f"      ✓ 成功")
        return True
    except Exception as e:
        print(f"      ✗ 失败: {str(e)[:50]}")
        return False

def import_csv(db_name, csv_file, table_name):
    print(f"\n=== 导入CSV: {csv_file} -> {table_name} ===")
    conn = get_connection(db_name)
    cursor = conn.cursor()
    
    try:
        cursor.execute(f"DESCRIBE `{table_name}`")
        columns = [col['Field'] for col in cursor.fetchall()]
    except:
        print(f"  [ERROR] 表 {table_name} 不存在")
        conn.close()
        return
    
    csv_path = os.path.join(os.path.dirname(__file__), csv_file)
    if not os.path.exists(csv_path):
        print(f"  [ERROR] 文件不存在: {csv_path}")
        conn.close()
        return
    
    inserted = 0
    with open(csv_path, 'r', encoding='utf-8-sig') as f:
        reader = csv.reader(f)
        header = next(reader, None)
        if header is None:
            print(f"  [ERROR] CSV为空")
            conn.close()
            return
        
        col_count = len(header)
        placeholders = ', '.join(['%s'] * col_count)
        col_names = ', '.join([f'`{c}`' for c in columns[:col_count]])
        
        for row in reader:
            try:
                cursor.execute(f"INSERT IGNORE INTO `{table_name}` ({col_names}) VALUES ({placeholders})", row)
                inserted += 1
            except Exception as e:
                pass
    
    conn.commit()
    print(f"  ✓ 成功导入 {inserted} 条记录")
    conn.close()

def main():
    print("=" * 60)
    print("数据库初始化脚本")
    print("=" * 60)
    
    sql_dir = os.path.join(os.path.dirname(__file__), 'sql')
    
    print("\n" + "=" * 60)
    print("步骤1: 创建基础数据库")
    print("=" * 60)
    
    dbs = ['knowledge_base', 'auth_system', 'schedule_system', 'dingtalk_push']
    for db in dbs:
        check_db(db)
    
    print("\n" + "=" * 60)
    print("步骤2: 初始化 knowledge_base 数据库")
    print("=" * 60)
    
    conn = get_connection('knowledge_base')
    cursor = conn.cursor()
    
    base_sql_files = [
        os.path.join(sql_dir, 'init_all_databases.sql'),
        os.path.join(sql_dir, 'create_kafka_field_meta.sql'),
        os.path.join(sql_dir, 'kafka_field_meta.sql'),
    ]
    
    for sql_file in base_sql_files:
        if os.path.exists(sql_file):
            execute_sql_file(cursor, sql_file)
        else:
            print(f"  [WARN] 文件不存在: {sql_file}")
    
    cursor.execute("USE knowledge_base")
    
    fpa_rules_sql = """
    CREATE TABLE IF NOT EXISTS fpa_category_rules (
        id INT AUTO_INCREMENT PRIMARY KEY,
        category_code VARCHAR(50) NOT NULL,
        category_id INT NOT NULL,
        match_type VARCHAR(50) NOT NULL,
        match_pattern VARCHAR(255) NOT NULL,
        description TEXT,
        score INT DEFAULT 0,
        is_active TINYINT DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        INDEX idx_category (category_code, category_id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='FPA分类规则表';
    """
    create_table(cursor, 'fpa_category_rules', fpa_rules_sql)
    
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
        INDEX idx_field_enabled (kafka_field, is_enabled),
        UNIQUE KEY uk_field_key (kafka_field, dict_key)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Kafka字段通用字典表';
    """
    create_table(cursor, 'kafka_field_dict', kafka_field_dict_sql)
    
    additional_sql_files = [
        os.path.join(sql_dir, 'init_knowledge_base.sql'),
        os.path.join(sql_dir, 'create_kafka_field_cache.sql'),
        os.path.join(sql_dir, 'create_kafka_generation_history.sql'),
        os.path.join(sql_dir, 'create_es_field_mapping.sql'),
        os.path.join(sql_dir, 'create_fpa_evaluation_result_table.sql'),
        os.path.join(sql_dir, 'init_adjustment_factor_tables.sql'),
        os.path.join(sql_dir, 'create_dingtalk_schedule_config.sql'),
        os.path.join(sql_dir, 'create_keyword_history.sql'),
        os.path.join(sql_dir, 'init_spreadsheet.sql'),
        os.path.join(sql_dir, 'init_visit_log.sql'),
        os.path.join(sql_dir, 'add_is_deleted_to_dingtalk_push_config.sql'),
        os.path.join(sql_dir, 'add_selected_fields_to_kafka_history.sql'),
        os.path.join(sql_dir, 'add_remark_to_kafka_history.sql'),
        os.path.join(sql_dir, 'add_is_fixed_to_kafka_field_cache.sql'),
        os.path.join(sql_dir, 'add_custom_fields_to_generation_history.sql'),
        os.path.join(sql_dir, 'add_description_field.sql'),
        os.path.join(sql_dir, 'add_progress_fields_to_faq_preview_cache.sql'),
        os.path.join(sql_dir, 'add_soft_delete_to_dingtalk_config.sql'),
        os.path.join(sql_dir, 'alter_roster_table.sql'),
    ]
    
    for sql_file in additional_sql_files:
        if os.path.exists(sql_file):
            execute_sql_file(cursor, sql_file)
    
    conn.commit()
    
    cursor.execute("SHOW TABLES")
    tables_result = cursor.fetchall()
    tables = []
    for t in tables_result:
        for key in t.keys():
            tables.append(t[key])
            break
    print(f"\n  knowledge_base 表列表: {tables}")
    
    conn.close()
    
    print("\n" + "=" * 60)
    print("步骤3: 初始化 auth_system 数据库")
    print("=" * 60)
    
    conn = get_connection('auth_system')
    cursor = conn.cursor()
    cursor.execute("CREATE TABLE IF NOT EXISTS users (id INT AUTO_INCREMENT PRIMARY KEY, username VARCHAR(50) UNIQUE NOT NULL, email VARCHAR(100) UNIQUE, password_hash VARCHAR(255) NOT NULL, phone VARCHAR(20), role VARCHAR(20) DEFAULT 'user', is_active TINYINT DEFAULT 1, last_login TIMESTAMP NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;")
    cursor.execute("CREATE TABLE IF NOT EXISTS user_tokens (id INT AUTO_INCREMENT PRIMARY KEY, user_id INT NOT NULL, token VARCHAR(255) UNIQUE NOT NULL, expires_at TIMESTAMP NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;")
    cursor.execute("CREATE TABLE IF NOT EXISTS login_logs (id INT AUTO_INCREMENT PRIMARY KEY, user_id INT, username VARCHAR(50), ip_address VARCHAR(45), user_agent TEXT, login_status VARCHAR(20), login_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;")
    cursor.execute("INSERT IGNORE INTO users (username, email, password_hash, role) VALUES ('admin', 'admin@example.com', 'pbkdf2:sha256:260000$default$admin123', 'admin');")
    conn.commit()
    cursor.execute("SHOW TABLES")
    tables_result = cursor.fetchall()
    tables = []
    for t in tables_result:
        for key in t.keys():
            tables.append(t[key])
            break
    print(f"  auth_system 表列表: {tables}")
    conn.close()
    
    print("\n" + "=" * 60)
    print("步骤4: 初始化 schedule_system 数据库")
    print("=" * 60)
    
    conn = get_connection('schedule_system')
    cursor = conn.cursor()
    cursor.execute("CREATE TABLE IF NOT EXISTS staff (id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(50) NOT NULL, employee_id VARCHAR(20) UNIQUE, department VARCHAR(50), position VARCHAR(50), is_active TINYINT DEFAULT 1, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;")
    cursor.execute("CREATE TABLE IF NOT EXISTS roster (id INT AUTO_INCREMENT PRIMARY KEY, staff_id INT NOT NULL, shift_date DATE NOT NULL, shift_type VARCHAR(20), shift_start TIME, shift_end TIME, remark TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;")
    cursor.execute("CREATE TABLE IF NOT EXISTS leave_requests (id INT AUTO_INCREMENT PRIMARY KEY, staff_id INT NOT NULL, leave_type VARCHAR(20), start_date DATE NOT NULL, end_date DATE NOT NULL, reason TEXT, status VARCHAR(20) DEFAULT 'pending', approved_by INT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;")
    conn.commit()
    cursor.execute("SHOW TABLES")
    tables_result = cursor.fetchall()
    tables = []
    for t in tables_result:
        for key in t.keys():
            tables.append(t[key])
            break
    print(f"  schedule_system 表列表: {tables}")
    conn.close()
    
    print("\n" + "=" * 60)
    print("步骤5: 初始化 dingtalk_push 数据库")
    print("=" * 60)
    
    conn = get_connection('dingtalk_push')
    cursor = conn.cursor()
    execute_sql_file(cursor, os.path.join(sql_dir, 'init_dingtalk_push_db.sql'))
    execute_sql_file(cursor, os.path.join(sql_dir, 'create_dingtalk_push_tables.sql'))
    conn.commit()
    cursor.execute("SHOW TABLES")
    tables_result = cursor.fetchall()
    tables = []
    for t in tables_result:
        for key in t.keys():
            tables.append(t[key])
            break
    print(f"  dingtalk_push 表列表: {tables}")
    conn.close()
    
    print("\n" + "=" * 60)
    print("步骤6: 导入数据")
    print("=" * 60)
    
    conn = get_connection('knowledge_base')
    cursor = conn.cursor()
    
    data_files = [
        os.path.join(sql_dir, 'run', 'data_inserts.sql'),
        os.path.join(sql_dir, 'insert_adjustment_factor_data.sql'),
        os.path.join(sql_dir, 'init_kafka_field_dict.sql'),
        os.path.join(sql_dir, 'update_kafka_field_remarks.sql'),
        os.path.join(sql_dir, 'fix_scale_timing.sql'),
        os.path.join(sql_dir, 'cleanup_duplicates.sql'),
        os.path.join(sql_dir, 'sch.sql'),
    ]
    
    for sql_file in data_files:
        if os.path.exists(sql_file):
            print(f"\n执行: {os.path.basename(sql_file)}")
            execute_sql_file(cursor, sql_file)
    
    conn.commit()
    conn.close()
    
    print("\n" + "=" * 60)
    print("步骤7: 导入CSV数据")
    print("=" * 60)
    
    import_csv('knowledge_base', 'sql/fpa_category_rules.csv', 'fpa_category_rules')
    
    kafka_csv_files = [
        'sql/kafka_field/field_name_cn.csv',
        'sql/kafka_field/effect_ne.csv',
        'sql/kafka_field/effect_service.csv',
        'sql/kafka_field/network_type_top.csv',
    ]
    
    for csv_file in kafka_csv_files:
        import_csv('knowledge_base', csv_file, 'kafka_field_dict')
    
    print("\n" + "=" * 60)
    print("数据库初始化完成！")
    print("=" * 60)

if __name__ == '__main__':
    main()
