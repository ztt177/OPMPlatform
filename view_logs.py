import sys
import os

log_dir = os.path.join(os.path.dirname(__file__), 'logs')

def list_log_files():
    print("=== 日志文件列表 ===")
    files = sorted([f for f in os.listdir(log_dir) if f.endswith('.log')], reverse=True)
    for i, f in enumerate(files):
        path = os.path.join(log_dir, f)
        size = os.path.getsize(path)
        print(f"{i+1}. {f} ({size} bytes)")
    return files

def view_log_file(filename, lines=50):
    path = os.path.join(log_dir, filename)
    print(f"\n=== {filename} (最后{lines}行) ===")
    try:
        with open(path, 'r', encoding='utf-8') as f:
            content = f.readlines()
            for line in content[-lines:]:
                print(line.rstrip())
    except Exception as e:
        print(f"读取失败: {e}")

def view_errors(filename):
    path = os.path.join(log_dir, filename)
    print(f"\n=== {filename} (错误日志) ===")
    try:
        with open(path, 'r', encoding='utf-8') as f:
            for line in f:
                if 'ERROR' in line or 'Exception' in line or 'Traceback' in line:
                    print(line.rstrip())
    except Exception as e:
        print(f"读取失败: {e}")

def tail_log(filename):
    path = os.path.join(log_dir, filename)
    print(f"\n=== 实时监控 {filename} (Ctrl+C 退出) ===")
    try:
        with open(path, 'r', encoding='utf-8') as f:
            f.seek(0, os.SEEK_END)
            while True:
                line = f.readline()
                if line:
                    print(line.rstrip())
                else:
                    import time
                    time.sleep(1)
    except KeyboardInterrupt:
        print("\n监控已停止")
    except Exception as e:
        print(f"读取失败: {e}")

if __name__ == '__main__':
    files = list_log_files()
    
    if len(sys.argv) > 1:
        cmd = sys.argv[1]
        
        if cmd == '-e' and len(sys.argv) > 2:
            view_errors(sys.argv[2])
        elif cmd == '-f' and len(sys.argv) > 2:
            tail_log(sys.argv[2])
        elif cmd in files:
            lines = int(sys.argv[2]) if len(sys.argv) > 2 else 50
            view_log_file(cmd, lines)
        else:
            print(f"文件 {cmd} 不存在")
    else:
        print("\n使用方法:")
        print("  python view_logs.py <文件名> [行数]    # 查看指定日志文件")
        print("  python view_logs.py -e <文件名>         # 只查看错误日志")
        print("  python view_logs.py -f <文件名>         # 实时监控日志(tail -f)")
        print("\n示例:")
        print("  python view_logs.py app_20260701.log 100")
        print("  python view_logs.py -e app_20260701.log")
        print("  python view_logs.py -f app_20260701.log")