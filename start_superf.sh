#!/bin/bash

# 设置 Qt 使用无头模式（不需要 X 服务器）
export QT_QPA_PLATFORM=offscreen
export DISPLAY=:0

# 设置 PYTHONPATH 以确保所有模块都能正确导入
export PYTHONPATH=$PYTHONPATH:/home/danicayang/SuperF_basic_4lines

# 激活 Conda 环境 - 使用完整路径并确保正确激活
source /home/danicayang/miniforge3/bin/activate
conda activate cv

# 切换到程序目录
cd /home/danicayang/SuperF_basic_4lines

# 启动程序，重定向输出到日志文件
python main.py > /home/danicayang/superf_log.txt 2>&1