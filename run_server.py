#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
使用 waitress 生产服务器启动 Flask 应用
"""
from waitress import serve
from app import app
import logging
import os

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-8s | %(name)-30s | %(message)s'
)
logger = logging.getLogger(__name__)

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5004))
    logger.info(f"正在启动生产服务器，端口：{port}...")

    try:
        serve(
            app,
            host='0.0.0.0',
            port=port,
            threads=4,
            url_prefix='/'
        )
    except Exception as e:
        logger.error(f"服务器启动失败：{e}")
        raise