#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Windows兼容工具模块
提供Linux命令的Windows等价实现
"""
import subprocess
import os
import sys
import tarfile
import tempfile
import shutil
from pathlib import Path
from datetime import datetime

# 判断是否为Windows系统
IS_WINDOWS = sys.platform.startswith('win')


def run_command(cmd, cwd=None, check=True, timeout=None, capture_output=True):
    """执行命令并返回结果（跨平台）"""
    try:
        result = subprocess.run(
            cmd,
            shell=True,
            cwd=cwd,
            capture_output=capture_output,
            text=True,
            check=False,
            timeout=timeout
        )
        return result.returncode == 0, result.stdout.strip(), result.stderr.strip()
    except subprocess.CalledProcessError as e:
        return False, "", str(e)
    except subprocess.TimeoutExpired:
        return False, "", "Command timed out"


def get_pids_by_port(port):
    """获取占用指定端口的进程PID（跨平台）"""
    if IS_WINDOWS:
        # Windows: 使用 netstat 获取占用端口的连接，然后获取进程ID
        cmd = f'netstat -ano | findstr ":{port}"'
        success, stdout, _ = run_command(cmd)
        if success and stdout:
            pids = set()
            for line in stdout.split('\n'):
                parts = line.split()
                if len(parts) >= 5 and 'LISTENING' in line:
                    # 找到 LISTENING 状态的连接
                    for i, part in enumerate(parts):
                        if part == 'LISTENING' and i > 0:
                            try:
                                pid = int(parts[i - 1])
                                pids.add(pid)
                            except (ValueError, IndexError):
                                pass
            return list(pids)
        return []
    else:
        # Linux: 使用 lsof
        cmd = f"lsof -ti:{port}"
        success, stdout, _ = run_command(cmd)
        if success and stdout:
            return [int(pid) for pid in stdout.strip().split('\n') if pid.strip()]
        return []


def kill_process(pid, force=True):
    """终止进程（跨平台）"""
    if IS_WINDOWS:
        cmd = f'taskkill /F /PID {pid}'
    else:
        cmd = f'kill -9 {pid}' if force else f'kill {pid}'
    return run_command(cmd)


def get_pids_by_name(name_pattern):
    """根据进程名获取PID列表（跨平台）"""
    if IS_WINDOWS:
        # Windows: 使用 tasklist 查找进程
        cmd = f'tasklist /FI "IMAGENAME eq python*" /FO CSV /NH'
        success, stdout, _ = run_command(cmd)
        if success and stdout:
            pids = []
            for line in stdout.split('\n'):
                if name_pattern.lower() in line.lower():
                    parts = line.split(',')
                    if len(parts) >= 2:
                        try:
                            pid = int(parts[1].strip('"'))
                            pids.append(pid)
                        except (ValueError, IndexError):
                            pass
            return pids
        return []
    else:
        # Linux: 使用 ps 和 grep
        cmd = f"ps aux | grep '{name_pattern}' | grep -v grep | awk '{{print $2}}'"
        success, stdout, _ = run_command(cmd)
        if success and stdout:
            return [int(pid) for pid in stdout.strip().split('\n') if pid.strip()]
        return []


def kill_process_by_name(name_pattern, force=True):
    """根据进程名终止进程（跨平台）"""
    pids = get_pids_by_name(name_pattern)
    results = []
    for pid in pids:
        success, _, _ = kill_process(pid, force)
        results.append((pid, success))
    return results


def get_process_list():
    """获取进程列表（跨平台）"""
    if IS_WINDOWS:
        cmd = 'tasklist /FO CSV /NH'
        success, stdout, _ = run_command(cmd)
        if success and stdout:
            processes = []
            for line in stdout.split('\n'):
                if line.strip():
                    parts = line.split(',')
                    if len(parts) >= 5:
                        processes.append({
                            'name': parts[0].strip('"'),
                            'pid': int(parts[1].strip('"')),
                            'session': parts[2].strip('"'),
                            'memory': parts[4].strip('"')
                        })
            return processes
        return []
    else:
        cmd = 'ps aux'
        success, stdout, _ = run_command(cmd)
        if success and stdout:
            processes = []
            for line in stdout.split('\n')[1:]:  # 跳过标题行
                parts = line.split()
                if len(parts) >= 11:
                    processes.append({
                        'user': parts[0],
                        'pid': int(parts[1]),
                        'cpu': parts[2],
                        'mem': parts[3],
                        'vsz': parts[4],
                        'rss': parts[5],
                        'tty': parts[6],
                        'stat': parts[7],
                        'start': parts[8],
                        'time': parts[9],
                        'command': ' '.join(parts[10:])
                    })
            return processes
        return []


def create_tarball(source_dir, output_path, exclude_patterns=None):
    """创建tar.gz压缩包（跨平台，使用Python的tarfile模块）"""
    if exclude_patterns is None:
        exclude_patterns = []

    try:
        with tarfile.open(output_path, 'w:gz') as tar:
            source_path = Path(source_dir)
            for root, dirs, files in os.walk(source_path):
                # 排除目录
                dirs[:] = [d for d in dirs if not any(
                    pattern in os.path.join(root, d) for pattern in exclude_patterns
                )]

                for file in files:
                    file_path = os.path.join(root, file)
                    # 排除文件
                    if any(pattern in file_path for pattern in exclude_patterns):
                        continue

                    # 添加到tar包
                    arcname = os.path.relpath(file_path, os.path.dirname(source_dir))
                    tar.add(file_path, arcname=arcname)
        return True
    except Exception as e:
        print(f"创建压缩包失败: {e}")
        return False


def extract_tarball(tar_path, dest_dir):
    """解压tar.gz压缩包（跨平台，使用Python的tarfile模块）"""
    try:
        with tarfile.open(tar_path, 'r:gz') as tar:
            tar.extractall(dest_dir)
        return True
    except Exception as e:
        print(f"解压失败: {e}")
        return False


def read_file_tail(file_path, lines=20):
    """读取文件最后N行（跨平台）"""
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            all_lines = f.readlines()
            return ''.join(all_lines[-lines:])
    except Exception as e:
        return f"读取文件失败: {e}"


def start_background_process(cmd, cwd=None, env=None, log_file=None):
    """启动后台进程（跨平台）"""
    if IS_WINDOWS:
        # Windows下使用 subprocess.Popen 实现后台运行
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startupinfo.wShowWindow = subprocess.SW_HIDE

        if log_file:
            # 重定向输出到日志文件
            log_handle = open(log_file, 'a', encoding='utf-8')
            process = subprocess.Popen(
                cmd,
                shell=True,
                cwd=cwd,
                env=env,
                stdout=log_handle,
                stderr=subprocess.STDOUT,
                startupinfo=startupinfo,
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
            )
            log_handle.close()
        else:
            process = subprocess.Popen(
                cmd,
                shell=True,
                cwd=cwd,
                env=env,
                startupinfo=startupinfo,
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
            )
        return process
    else:
        # Linux下使用 nohup
        full_cmd = f"nohup {cmd} > {log_file} 2>&1 &" if log_file else f"nohup {cmd} > /dev/null 2>&1 &"
        process = subprocess.Popen(
            full_cmd,
            shell=True,
            cwd=cwd,
            env=env
        )
        return process


def check_port_listening(port):
    """检查端口是否在监听（跨平台）"""
    if IS_WINDOWS:
        cmd = f'netstat -ano | findstr ":{port}" | findstr "LISTENING"'
        success, stdout, _ = run_command(cmd)
        return success and bool(stdout)
    else:
        cmd = f"lsof -i:{port} | grep LISTEN"
        success, stdout, _ = run_command(cmd)
        return success and bool(stdout)


def get_file_count(directory, pattern="*"):
    """统计目录下的文件数量（跨平台）"""
    try:
        path = Path(directory)
        if not path.exists():
            return 0
        return sum(1 for _ in path.rglob(pattern) if _.is_file())
    except Exception:
        return 0
