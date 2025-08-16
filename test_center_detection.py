# -*- coding: utf-8 -*-
"""
黑框中心检测测试程序
此程序用于测试和可视化黑框检测和中心点计算的过程
"""

import cv2
import numpy as np
import time
from black_propotion import VisionProcessor
from config import DEBUG_CONFIG

def debug_print(msg, color=None):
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

def main():
    # 初始化摄像头
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("无法打开摄像头")
        return
    
    # 设置摄像头参数
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
    
    # 初始化视觉处理器
    vision = VisionProcessor()
    
    # 创建窗口
    cv2.namedWindow('原始图像', cv2.WINDOW_NORMAL)
    cv2.namedWindow('HSV通道', cv2.WINDOW_NORMAL)
    cv2.namedWindow('黑色区域二值图', cv2.WINDOW_NORMAL)
    cv2.namedWindow('中心点检测', cv2.WINDOW_NORMAL)
    
    # 统计信息
    frame_count = 0
    start_time = time.time()
    detection_success_count = 0
    
    print("按 'q' 退出，按 's' 保存当前图像")
    
    while True:
        ret, frame = cap.read()
        if not ret:
            print("无法读取摄像头帧")
            break
        
        # 复制原始帧用于显示
        original_frame = frame.copy()
        
        # 计算帧率
        frame_count += 1
        elapsed_time = time.time() - start_time
        fps = frame_count / elapsed_time
        
        # 显示帧率
        cv2.putText(original_frame, f"FPS: {fps:.2f}", (10, 30), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        
        # 转换到HSV空间并分离通道
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        h, s, v = cv2.split(hsv)
        
        # 创建HSV可视化图像
        hsv_visualization = np.hstack((h, s, v))
        hsv_visualization = cv2.cvtColor(hsv_visualization, cv2.COLOR_GRAY2BGR)
        
        # 处理帧并获取结果
        start_process = time.time()
        results = vision.process_frame_for_targeting(frame)
        process_time = time.time() - start_process
        
        black_found = results.get('black_found', False)
        contour = results.get('contour', None)
        black_mask = results.get('black_mask', None) if 'black_mask' in results else np.zeros_like(h)
        
        # 创建结果可视化图像
        result_frame = frame.copy()
        
        # 获取图像尺寸
        h_frame, w_frame = frame.shape[:2]
        screen_center_x = w_frame // 2
        screen_center_y = h_frame // 2
        
        # 绘制屏幕中心十字和竖直中线
        cv2.line(result_frame, (screen_center_x-15, screen_center_y), (screen_center_x+15, screen_center_y), (255, 255, 255), 2)
        cv2.line(result_frame, (screen_center_x, screen_center_y-15), (screen_center_x, screen_center_y+15), (255, 255, 255), 2)
        cv2.line(result_frame, (screen_center_x, 0), (screen_center_x, h_frame), (0, 255, 255), 1)
        
        if black_found and contour is not None:
            detection_success_count += 1
            
            # 绘制轮廓
            cv2.drawContours(result_frame, [contour], -1, (0, 255, 0), 2)
            
            # 计算并绘制对角线中心
            diagonal_center, corner_points = vision.find_contour_diagonal_center(contour)
            
            # 绘制角点
            if corner_points is not None:
                for i, point in enumerate(corner_points):
                    cv2.circle(result_frame, tuple(point), 5, (255, 0, 255), -1)
                    cv2.putText(result_frame, str(i), tuple(point + np.array([10, 10])), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 255), 1)
                
                # 绘制对角线
                if len(corner_points) == 4:
                    points = corner_points
                    # 按照排序方法
                    sorted_by_y = points[np.argsort(points[:, 1])]
                    top_points = sorted_by_y[:2]
                    bottom_points = sorted_by_y[2:]
                    
                    top_sorted = top_points[np.argsort(top_points[:, 0])]
                    top_left, top_right = top_sorted[0], top_sorted[1]
                    
                    bottom_sorted = bottom_points[np.argsort(bottom_points[:, 0])]
                    bottom_left, bottom_right = bottom_sorted[0], bottom_sorted[1]
                    
                    # 绘制对角线
                    cv2.line(result_frame, tuple(top_left), tuple(bottom_right), (255, 255, 0), 1)
                    cv2.line(result_frame, tuple(top_right), tuple(bottom_left), (255, 255, 0), 1)
            
            # 绘制中心点
            if diagonal_center is not None:
                cv2.circle(result_frame, diagonal_center, 8, (255, 255, 0), 2)
                cv2.putText(result_frame, "Diagonal Center", 
                           (diagonal_center[0] + 15, diagonal_center[1] + 15), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 1)
                
                # 绘制从中心到竖直中线的连线
                cv2.line(result_frame, (screen_center_x, diagonal_center[1]), diagonal_center, (0, 255, 255), 2)
                
                # 计算并显示偏移量
                offset_x = diagonal_center[0] - screen_center_x
                tolerance = 25  # 对准容差（像素）
                
                # 显示偏移量
                cv2.putText(result_frame, f"Offset X: {offset_x}", 
                           (10, h_frame - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
                
                # 显示是否在容差范围内
                in_tolerance = abs(offset_x) <= tolerance
                status_text = f"状态: {'已对准' if in_tolerance else '未对准'}"
                status_color = (0, 255, 0) if in_tolerance else (0, 0, 255)
                cv2.putText(result_frame, status_text, 
                           (10, h_frame - 40), cv2.FONT_HERSHEY_SIMPLEX, 0.5, status_color, 1)
        
        # 显示处理时间和检测成功率
        cv2.putText(result_frame, f"处理时间: {process_time*1000:.1f}ms", (10, 60), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        
        detection_rate = detection_success_count / frame_count * 100
        cv2.putText(result_frame, f"检测成功率: {detection_rate:.1f}%", (10, 90), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        
        # 显示黑框检测状态
        status = "黑框状态: " + ("检测到" if black_found else "未检测到")
        status_color = (0, 255, 0) if black_found else (0, 0, 255)
        cv2.putText(result_frame, status, (10, 120), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, status_color, 2)
        
        # 显示图像
        cv2.imshow('原始图像', original_frame)
        cv2.imshow('HSV通道', hsv_visualization)
        cv2.imshow('黑色区域二值图', black_mask)
        cv2.imshow('中心点检测', result_frame)
        
        # 检查键盘输入
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'):
            print("退出程序")
            break
        elif key == ord('s'):
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            cv2.imwrite(f"test_frame_{timestamp}.jpg", frame)
            cv2.imwrite(f"test_result_{timestamp}.jpg", result_frame)
            print(f"图像已保存: test_frame_{timestamp}.jpg 和 test_result_{timestamp}.jpg")
    
    # 释放资源
    cap.release()
    cv2.destroyAllWindows()
    
    # 打印统计信息
    print(f"\n测试结束，统计信息:")
    print(f"总帧数: {frame_count}")
    print(f"平均帧率: {fps:.2f} FPS")
    print(f"检测成功帧数: {detection_success_count}")
    print(f"检测成功率: {detection_rate:.1f}%")

if __name__ == "__main__":
    main()
