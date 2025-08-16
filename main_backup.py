# -*- coding: utf-8 -*-
"""
极简黑框自动对准主程序 - 多线程版本
逻辑：检测黑框 → 无则右转15度 → 有则微调5度 → 对准后激光发射
"""


import cv2
import time
import signal
import sys
import threading
import queue
import math
import numpy as np
from config import CAMERA_CONFIG, DEBUG_CONFIG, SYSTEM_CONFIG, UART_CONFIG, HARDWARE_LIMITS
from black_propotion import VisionProcessor
from comm import CommunicationManager

def debug_                # 有效黑框，微调和激光逻辑
                comm.fine_tuning_mode = True
                h, w = frame_shape
                vertical_center_x = w // 2
                offset_x = diagonal_center[0] - vertical_center_x
                tolerance = 5
                debug_print(f"黑框对角线中心: {diagonal_center}, 竖直中线: {vertical_center_x}, 偏移: {offset_x}")

                if abs(offset_x) < tolerance:e):
    """调试输出，支持颜色"""
    if DEBUG_CONFIG['enable_console_output']:
        # ANSI颜色代码
        colors = {
            'red': '\033[91m',
            'green': '\033[92m',
            'yellow': '\033[93m',
            'blue': '\033[94m',
            'magenta': '\033[95m',  # 粉色/洋红色
            'cyan': '\033[96m',
            'white': '\033[97m',
            'reset': '\033[0m'
        }
        
        if color and color in colors:
            print(f"{colors[color]}{msg}{colors['reset']}")
        else:
            print(msg)

def has_white_inside(frame, contour):
    # 获取轮廓的最小外接矩形
    x, y, w, h = cv2.boundingRect(contour)
    roi = frame[y:y+h, x:x+w]
    # 转为灰度
    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    # 统计白色像素比例
    white_ratio = np.sum(gray > 220) / (w * h)
    return white_ratio > 0.2  # 比例阈值可调整

# 全局变量用于资源管理和线程通信
vision = None
comm = None
cap = None
vision_thread = None
control_thread = None
shutdown_event = threading.Event()

detection_queue = queue.Queue(maxsize=5)  # 检测结果队列

def signal_handler(sig, frame):
    """处理Ctrl+C信号"""
    print("\n收到中断信号，正在安全关闭系统...")
    
    # 设置关闭标志
    shutdown_event.set()
    
    # 发送444444指令给下位机
    if comm:
        try:
            debug_print("发送关闭指令444444给下位机...")
            comm.send_command(444444, "系统关闭指令", need_ack=True)
            time.sleep(0.5)  # 等待指令发送完成
        except Exception as e:
            print(f"发送关闭指令失败: {e}")
    
    # 等待线程结束
    if vision_thread and vision_thread.is_alive():
        vision_thread.join(timeout=2.0)
    if control_thread and control_thread.is_alive():
        control_thread.join(timeout=2.0)
    
    # 关闭资源
    cleanup_resources()
    
    print("系统已安全关闭")
    sys.exit(0)

def cleanup_resources():
    """清理系统资源"""
    global vision, comm, cap
    
    if cap:
        cap.release()
    if vision:
        vision.close()
    if comm:
        comm.close()
    cv2.destroyAllWindows()

def vision_processing_thread():
    """视觉处理线程 - 使用与test_updated_diagonal相同的参数"""
    global cap, vision
    
    try:
        # 初始化摄像头 - 使用与test_updated_diagonal相同的参数
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            print("无法打开摄像头")
            return
        
        # 设置摄像头参数 - 与test_updated_diagonal保持一致
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
        
        # 初始化视觉处理器
        vision = VisionProcessor()
        
        debug_print("视觉处理线程启动", 'green')

        
        # 跳帧计数器
        frame_counter = 0

        while not shutdown_event.is_set():
            ret, frame = cap.read()
            if not ret:
                debug_print("无法读取摄像头帧", 'red')
                time.sleep(0.1)
                continue
                
            # 实现跳帧处理，降低处理频率
            frame_counter += 1
            if frame_counter % SYSTEM_CONFIG['processing_skip_frames'] != 0:
                continue

            # 使用black_propotion中的方法检测黑框
            results = vision.process_frame_for_targeting(frame)
            black_found = results.get('black_found', False)
            contour = results.get('contour', None)
            corner_points = None
            is_white_inside = False
            # 只有判定为有效黑框时才计算中心点和角点
            if black_found and contour is not None:
                diagonal_center, corner_points = vision.find_contour_diagonal_center(contour)
                if corner_points is not None and len(corner_points) == 4:
                    mask = np.zeros(frame.shape[:2], dtype=np.uint8)
                    pts = np.array(corner_points, dtype=np.int32)
                    cv2.fillPoly(mask, [pts], 255)
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                    white_pixels = np.sum((gray > 220) & (mask == 255))
                    total_pixels = np.sum(mask == 255)
                    if total_pixels > 0:
                        white_ratio = white_pixels / total_pixels
                        is_white_inside = white_ratio > 0.2  # 比例阈值可调整
                results['valid_black_frame'] = is_white_inside
                if is_white_inside:
                    results['black_center'] = diagonal_center
                    results['corner_points'] = corner_points
                else:
                    results['black_center'] = None
                    results['corner_points'] = None
            else:
                results['valid_black_frame'] = False
                results['black_center'] = None
                results['corner_points'] = None
            # 简化调试输出
            if results['valid_black_frame']:
                debug_print("✅ 黑框内有白色，判定为有效黑框", 'green')
            else:
                debug_print("❌ 黑框内无白色，不判定为有效黑框", 'red')
            
            # 创建显示帧
            display_frame = frame.copy()
            
            # 获取图像尺寸
            h, w = frame.shape[:2]
            screen_center_x = w // 2
            screen_center_y = h // 2
            
            # # 绘制屏幕中心十字
            # cv2.line(display_frame, (screen_center_x-15, screen_center_y), (screen_center_x+15, screen_center_y), (255, 255, 255), 2)
            # cv2.line(display_frame, (screen_center_x, screen_center_y-15), (screen_center_x, screen_center_y+15), (255, 255, 255), 2)
            
            # 绘制屏幕竖直中线（黄色）
            vertical_center_x = w // 2
            cv2.line(display_frame, (vertical_center_x, 0), (vertical_center_x, h), (0, 255, 255), 1)
            
            if black_found and 'contour' in results:
                contour = results['contour']
                diagonal_center, corner_points = vision.find_contour_diagonal_center(contour)
                results['black_center'] = diagonal_center
                results['valid_black_frame'] = True
                # 绘制轮廓和中心点
                cv2.drawContours(display_frame, [contour], -1, (0, 255, 0), 2)
                cv2.circle(display_frame, diagonal_center, 5, (0, 0, 255), -1)
                if corner_points is not None and len(corner_points) == 4:
                    for i in range(4):
                        cv2.line(display_frame, tuple(corner_points[i]), tuple(corner_points[(i+1)%4]), (0, 255, 0), 2)
                    points = corner_points
                    sorted_by_y = points[np.argsort(points[:, 1])]
                    top_points = sorted_by_y[:2]
                    bottom_points = sorted_by_y[2:]
                    top_sorted = top_points[np.argsort(top_points[:, 0])]
                    top_left, top_right = top_sorted[0], top_sorted[1]
                    bottom_sorted = bottom_points[np.argsort(bottom_points[:, 0])]
                    bottom_left, bottom_right = bottom_sorted[0], bottom_sorted[1]
                    cv2.line(display_frame, tuple(top_left), tuple(bottom_right), (255, 0, 0), 1)
                    cv2.line(display_frame, tuple(top_right), tuple(bottom_left), (255, 0, 0), 1)
            else:
                results['valid_black_frame'] = False

                # 只有在 results 里有 contour 时才绘制
                if 'contour' in results and results['contour'] is not None:
                    contour = results['contour']
                    cv2.drawContours(display_frame, [contour], -1, (0, 255, 0), 2)

                    # 使用增强版的透视对角线方法找中心
                    diagonal_center, corner_points = vision.find_contour_diagonal_center(contour)

                    # 绘制黑框对角线中心点（红色）
                    cv2.circle(display_frame, diagonal_center, 5, (0, 0, 255), -1)

                    # 绘制黑框四边形边框和对角线
                    if corner_points is not None and len(corner_points) == 4:
                        for i in range(4):
                            cv2.line(display_frame, tuple(corner_points[i]), tuple(corner_points[(i+1)%4]), (0, 255, 0), 2)
                        points = corner_points
                        sorted_by_y = points[np.argsort(points[:, 1])]
                        top_points = sorted_by_y[:2]
                        bottom_points = sorted_by_y[2:]
                        top_sorted = top_points[np.argsort(top_points[:, 0])]
                        top_left, top_right = top_sorted[0], top_sorted[1]
                        bottom_sorted = bottom_points[np.argsort(bottom_points[:, 0])]
                        bottom_left, bottom_right = bottom_sorted[0], bottom_sorted[1]
                        cv2.line(display_frame, tuple(top_left), tuple(bottom_right), (255, 0, 0), 1)
                        cv2.line(display_frame, tuple(top_right), tuple(bottom_left), (255, 0, 0), 1)
                # results['valid_black_frame'] = False
                
                # # 绘制轮廓
                # cv2.drawContours(display_frame, [contour], -1, (0, 255, 0), 2)
                
                # # 使用增强版的透视对角线方法找中心
                # diagonal_center, corner_points = vision.find_contour_diagonal_center(contour)
                
                # 计算对角线中心与屏幕中心的偏移量
                # dx = diagonal_center[0] - screen_center_x
                # dy = diagonal_center[1] - screen_center_y
                
                # debug_print(f"对角线中心点偏移量: dx={dx}, dy={dy}", 'cyan')
                
                # # 将结果放入队列
                # detection_result = {
                #     'black_found': True,
                #     'black_center': diagonal_center,
                #     'offset_x': dx,
                #     'corner_points': corner_points
                # }
                
                # 绘制黑框对角线中心点（红色）
                # cv2.circle(display_frame, diagonal_center, 5, (0, 0, 255), -1)
                
                # # 绘制黑框四边形边框和对角线
                # if corner_points is not None and len(corner_points) == 4:
                #     # 绘制四边形边框
                #     for i in range(4):
                #         cv2.line(display_frame, tuple(corner_points[i]), tuple(corner_points[(i+1)%4]), (0, 255, 0), 2)
                    
                #     # 绘制对角线
                #     points = corner_points
                #     sorted_by_y = points[np.argsort(points[:, 1])]
                #     top_points = sorted_by_y[:2]
                #     bottom_points = sorted_by_y[2:]
                    
                #     top_sorted = top_points[np.argsort(top_points[:, 0])]
                #     top_left, top_right = top_sorted[0], top_sorted[1]
                    
                #     bottom_sorted = bottom_points[np.argsort(bottom_points[:, 0])]
                #     bottom_left, bottom_right = bottom_sorted[0], bottom_sorted[1]
                    
                #     # 绘制对角线
                #     cv2.line(display_frame, tuple(top_left), tuple(bottom_right), (255, 0, 0), 1)  # 蓝色
                #     cv2.line(display_frame, tuple(top_right), tuple(bottom_left), (255, 0, 0), 1)  # 蓝色
                
                # 显示偏移量
                # cv2.putText(display_frame, f"X-Offset: {dx}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)

            cv2.imshow('Black Frame Detection', display_frame)

            # 检查退出键
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                debug_print("收到退出信号")
                shutdown_event.set()
                break

            # 将检测结果放入队列，如果队列满了就丢弃旧的数据
            try:
                # 检查队列状态
                if detection_queue.qsize() > detection_queue.maxsize * 0.9:  # 队列接近满载
                    # 主动清理队列中较旧的数据
                    while detection_queue.qsize() > detection_queue.maxsize // 2:
                        try:
                            detection_queue.get_nowait()
                        except queue.Empty:
                            break
                    debug_print("队列接近满载，主动清理了一半旧数据", 'yellow')
                
                detection_queue.put_nowait({
                    'results': results,
                    'frame_shape': frame.shape[:2],
                    'frame': frame,  # 加入这一行
                    'timestamp': time.time()
                })
                if DEBUG_CONFIG['enable_console_output']:
                    debug_print(f"队列状态: {detection_queue.qsize()}/{detection_queue.maxsize}", 'blue')
            except queue.Full:
                # 队列满了，丢弃最老的数据
                try:
                    detection_queue.get_nowait()
                    detection_queue.put_nowait({
                        'results': results,
                        'frame_shape': frame.shape[:2],
                        'timestamp': time.time()
                    })
                    debug_print("队列已满，丢弃旧数据", 'red')
                except queue.Empty:
                    pass
    
    except Exception as e:
        print(f"视觉处理线程异常: {e}")
        shutdown_event.set()
    finally:
        if cap:
            cap.release()
        cv2.destroyAllWindows()
        debug_print("视觉处理线程结束")

def control_thread():
    """控制线程 - 处理检测结果并发送控制指令"""
    global comm
    last_offset_x = None
    stable_count = 0
    prev_black_found = False  # 新增变量，记录上一次是否识别到黑框
    
    try:
        # 初始化通信模块
        comm = CommunicationManager()
        comm.last_send_time = 0  # 修复属性缺失异常
        debug_print("控制线程启动", 'green')
        
        while not shutdown_event.is_set():
            try:
                # 从队列获取检测结果，超时时间使用配置值
                detection_data = detection_queue.get(timeout=HARDWARE_LIMITS['uart_timeout'])

                # 通信频率控制 - 确保两次指令发送之间有足够的间隔
                current_time = time.time()
                if SYSTEM_CONFIG['comm_throttle_enabled'] and (current_time - comm.last_send_time) < SYSTEM_CONFIG['comm_min_interval']:
                    # 如果距离上次发送时间太短，等待一段时间
                    time.sleep(SYSTEM_CONFIG['queue_processing_interval'])
                    # 将当前数据重新放回队列
                    detection_queue.put(detection_data)
                    continue

                results = detection_data['results']
                frame_shape = detection_data['frame_shape']
                frame = detection_data['frame']

                valid_black_frame = results.get('valid_black_frame', False)
                diagonal_center = results.get('black_center', None)

                # 只有有效黑框才允许后续识别和控制，否则直接右转15度
                if not valid_black_frame or diagonal_center is None:
                    comm.fine_tuning_mode = False
                    rotation_value = 15
                    debug_print(f"[发送] send_rotation_value: value={rotation_value}, type=large", 'magenta')
                    send_result = comm.send_rotation_value(rotation_value, 'large')
                    comm.last_send_time = time.time()
                    debug_print(f"未检测到有效黑框，发送15度旋转命令，结果: {send_result}", 'cyan')
                    prev_black_found = False
                    time.sleep(UART_CONFIG['send_interval'])
                    continue

                # 首次识别到有效黑框，先停止再反向补偿
                if valid_black_frame and not prev_black_found:
                    debug_print(f"首次识别到黑框，发送停止指令和反向补偿", 'yellow')
                    comm.send_command(444444, "停止舵机指令", need_ack=True)
                    comm.last_send_time = time.time()
                    time.sleep(0.1)
                    h, w = frame_shape
                    vertical_center_x = w // 2
                    offset_x = diagonal_center[0] - vertical_center_x
                    offset_y = 0
                    reverse_offset_x = -50  # 反向补偿一半偏移量
                    cmd_bytes = comm.format_offset_to_hex_cmd(reverse_offset_x, offset_y)
                    hex_str = ' '.join([f"{b:02X}" for b in cmd_bytes])
                    print(f"[调试] 发送反向补偿偏移指令十六进制数据: {hex_str}")
                    debug_print(f"[发送] send_command: bytes={cmd_bytes} (反向补偿)", 'yellow')
                    result = comm.send_command(cmd_bytes, "反向补偿", need_ack=True)
                    comm.last_send_time = time.time()
                    time.sleep(UART_CONFIG['send_interval'])
                    # 继续后续识别
                prev_black_found = valid_black_frame

                # 有效黑框，微调和激光逻辑
                comm.fine_tuning_mode = True
                h, w = frame_shape
                vertical_center_x = w // 2
                offset_x = diagonal_center[0] - vertical_center_x
                tolerance = 5
                debug_print(f"黑框对角线中心: {diagonal_center}, 竖直中线: {vertical_center_x}, 偏移: {offset_x}")
                fine_tune_threshold = 50  # 50像素分界值

                # 检测到黑框，直接用offset调整
                comm.fine_tuning_mode = True
                h, w = frame_shape
                vertical_center_x = w // 2
                offset_x = diagonal_center[0] - vertical_center_x
                tolerance = 5
                debug_print(f"黑框对角线中心: {diagonal_center}, 竖直中线: {vertical_center_x}, 偏移: {offset_x}")


                # 在while循环内（你的逻辑判断处）替换为如下：
                if abs(offset_x) < tolerance:
                    # 在容差范围，认为对准完成
                    debug_print(f"偏移量 {offset_x} 在容差范围 {tolerance} 内，对准完成", 'green')
                    debug_print(f"[发送] send_command: code=444444, 停止舵机指令", 'magenta')
                    comm.send_command(444444, "停止舵机指令", need_ack=True)
                    comm.last_send_time = time.time()
                    time.sleep(0.01)

                    # 检查稳定性
                    if last_offset_x is not None and (offset_x == last_offset_x or (offset_x == 0 and last_offset_x == 0)):
                        stable_count += 1
                    else:
                        stable_count = 1
                    last_offset_x = offset_x

                    debug_print(f"当前稳定计数: {stable_count}", 'cyan')

                    # 连续3轮稳定才开激光
                    if stable_count >= 3:
                        debug_print(f"[发送] send_command: code=400001, 激光开启", 'magenta')
                        comm.send_command(400001, "激光开启", need_ack=True)
                        comm.last_send_time = time.time()
                        debug_print("黑框已稳定对准竖直中线，激光发射！", 'magenta')
                        time.sleep(4.0)
                        comm.fine_tuning_mode = False
                        stable_count = 0  # 重置稳定计数
                    continue
                else:
                    # 只要有偏移就发送偏移调整命令
                    offset_y = 0  # 只对准x轴
                    cmd_bytes = comm.format_offset_to_hex_cmd(offset_x, offset_y)
                    hex_str = ' '.join([f"{b:02X}" for b in cmd_bytes])
                    print(f"[调试] 发送偏移指令十六进制数据: {hex_str}")
                    debug_print(f"[发送] send_command: bytes={cmd_bytes}")
                    result = comm.send_command(cmd_bytes, "偏移调整", need_ack=True)
                    debug_print(f"黑框偏{'右' if offset_x > 0 else '左'} {offset_x} 像素，发送偏移指令，结果: {result}", 'yellow')
                    comm.last_send_time = time.time()
                    stable_count = 0  # 只要有偏移就重置稳定计数
                    last_offset_x = offset_x
                    time.sleep(UART_CONFIG['send_interval'])
                    continue
                
            except queue.Empty:
                debug_print("控制线程等待数据：检测队列为空", 'blue')
                continue
            except Exception as e:
                debug_print(f"控制线程处理异常: {e}", 'red')
                # 遇到异常时，尝试短暂休眠，避免频繁错误
                time.sleep(0.2)

            # shutdown_event.set()  # 运行一次后立即结束循环
    
    except Exception as e:
        print(f"控制线程异常: {e}")
        shutdown_event.set()
    finally:
        if comm:
            comm.close()
        debug_print("控制线程结束")

def main():
    global vision_thread, control_thread
    
    # 注册信号处理器
    signal.signal(signal.SIGINT, signal_handler)
    
    print("黑框自动对准系统启动 (按Ctrl+C安全退出)")
    print("多线程版本 - 视觉处理和控制分离")
    
    try:
        # 启动视觉处理线程
        vision_thread = threading.Thread(target=vision_processing_thread, name="VisionThread")
        vision_thread.daemon = True
        vision_thread.start()
        
        # 启动控制线程
        control_thread = threading.Thread(target=control_thread, name="ControlThread")
        control_thread.daemon = True
        control_thread.start()
        
        # 主线程等待
        while not shutdown_event.is_set():
            # 检查线程状态
            if not vision_thread.is_alive():
                debug_print("视觉处理线程意外退出", 'red')
                break
            if not control_thread and control_thread.is_alive():
                debug_print("控制线程意外退出", 'red')
                break
            
            # 添加主线程延时，降低CPU使用率
            time.sleep(0.1)
    
    except KeyboardInterrupt:
        # 这个异常会被signal_handler处理，但为了代码完整性保留
        pass
    except Exception as e:
        print(f"系统运行异常: {e}")
        shutdown_event.set()
    finally:
        # 等待线程结束
        if vision_thread and vision_thread.is_alive():
            vision_thread.join(timeout=2.0)
        if control_thread and control_thread.is_alive():
            control_thread.join(timeout=2.0)
        
        # 确保资源被清理
        cleanup_resources()
        print("系统已关闭")

if __name__ == "__main__":
    main()
