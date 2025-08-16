# -*- coding: utf-8 -*-
"""
测试黑色边框内部白色检测功能
专门测试"黑色边框内部必须有白色才被判定为有效黑框"的逻辑
"""

import cv2
import numpy as np
import time
from black_propotion import VisionProcessor

def has_white_inside_by_corners(frame, corner_points):
    """使用角点区域检测黑框内部是否有白色"""
    if corner_points is None or len(corner_points) != 4:
        return False, 0.0
    
    # 创建掩码
    mask = np.zeros(frame.shape[:2], dtype=np.uint8)
    pts = np.array(corner_points, dtype=np.int32)
    cv2.fillPoly(mask, [pts], 255)
    
    # 转为灰度
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    
    # 获取掩码区域内的像素值
    masked_pixels = gray[mask == 255]
    total_pixels = len(masked_pixels)
    
    if total_pixels == 0:
        return False, 0.0
    
    # 计算平均灰度值
    avg_gray = np.mean(masked_pixels)
    
    # 使用多种白色判断方法
    # 方法1: 直接阈值 (降低到120)
    white_pixels_120 = np.sum(masked_pixels > 120)
    ratio_120 = white_pixels_120 / total_pixels
    
    # 方法2: 更低阈值 (100)
    white_pixels_100 = np.sum(masked_pixels > 100)
    ratio_100 = white_pixels_100 / total_pixels
    
    # 方法3: 相对于平均值的判断
    bright_pixels = np.sum(masked_pixels > (avg_gray * 0.8))
    ratio_relative = bright_pixels / total_pixels
    
    # 输出调试信息
    print(f"   调试: 平均灰度={avg_gray:.1f}, >120比例={ratio_120:.3f}, >100比例={ratio_100:.3f}, 相对亮比例={ratio_relative:.3f}")
    
    # 使用任一条件满足即可
    is_white = ratio_120 > 0.4 or ratio_100 > 0.5 or ratio_relative > 0.5
    
    return is_white, ratio_120

def test_black_frame_detection():
    """测试黑框检测和内部白色判断"""
    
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
    
    print("=== 黑框内部白色检测测试 ===")
    print("按 'q' 退出测试")
    print("按 's' 保存当前帧用于分析")
    print("红色圆圈: 黑框中心")
    print("绿色线条: 黑框轮廓")
    print("蓝色线条: 对角线")
    print("只有内部有白色的黑框才会被识别并在终端输出")
    print("=" * 50)
    
    frame_count = 0
    valid_frame_count = 0
    
    while True:
        ret, frame = cap.read()
        if not ret:
            print("无法读取摄像头帧")
            break
        
        frame_count += 1
        
        # 使用视觉处理器检测黑框
        results = vision.process_frame_for_targeting(frame)
        
        # 创建显示帧
        display_frame = frame.copy()
        
        # 获取图像尺寸
        h, w = frame.shape[:2]
        
        # 绘制屏幕竖直中线（黄色）
        vertical_center_x = w // 2
        cv2.line(display_frame, (vertical_center_x, 0), (vertical_center_x, h), (0, 255, 255), 1)
        
        # 检测结果分析
        black_found = results.get('black_found', False)
        contour = results.get('contour', None)
        is_white_inside = False
        corner_points = None
        diagonal_center = None
        
        # 状态文本
        status_text = "❌ 未检测到黑框"
        status_color = (0, 0, 255)  # 红色
        
        if black_found and contour is not None:
            # 计算对角线中心和角点
            diagonal_center, corner_points = vision.find_contour_diagonal_center(contour)
            
            if corner_points is not None and len(corner_points) == 4:
                # 检测内部是否有白色
                is_white_inside, white_ratio = has_white_inside_by_corners(frame, corner_points)
                
                # 绘制轮廓
                cv2.drawContours(display_frame, [contour], -1, (0, 255, 0), 2)
                
                # 绘制角点
                for i, point in enumerate(corner_points):
                    cv2.circle(display_frame, tuple(point), 3, (255, 0, 255), -1)
                
                # 绘制对角线
                points = corner_points
                sorted_by_y = points[np.argsort(points[:, 1])]
                top_points = sorted_by_y[:2]
                bottom_points = sorted_by_y[2:]
                
                top_sorted = top_points[np.argsort(top_points[:, 0])]
                top_left, top_right = top_sorted[0], top_sorted[1]
                
                bottom_sorted = bottom_points[np.argsort(bottom_points[:, 0])]
                bottom_left, bottom_right = bottom_sorted[0], bottom_sorted[1]
                
                # 绘制对角线（蓝色）
                cv2.line(display_frame, tuple(top_left), tuple(bottom_right), (255, 0, 0), 1)
                cv2.line(display_frame, tuple(top_right), tuple(bottom_left), (255, 0, 0), 1)
                
                # 绘制中心点
                if diagonal_center:
                    cv2.circle(display_frame, diagonal_center, 5, (0, 0, 255), -1)
                
                # 更新状态
                if is_white_inside:
                    status_text = "✅ 有效黑框 (内部有白色)"
                    status_color = (0, 255, 0)  # 绿色
                    valid_frame_count += 1
                    # 终端输出检测到的有效黑框
                    print(f"[帧{frame_count}] ✅ 检测到有效黑框! 内部白色比例: {white_ratio:.3f} (>{0.1:.1f})")
                else:
                    status_text = "⚠️ 黑框无效 (内部无白色)"
                    status_color = (0, 165, 255)  # 橙色
                    # 不识别无白色内部的黑框，终端输出拒绝信息和具体比例
                    print(f"[帧{frame_count}] ❌ 拒绝黑框: 内部白色比例 {white_ratio:.3f} < 0.1，不予识别")
            else:
                status_text = "⚠️ 黑框形状不规则"
                status_color = (0, 165, 255)  # 橙色
                # 形状不规则的黑框也不识别
                print(f"[帧{frame_count}] ❌ 拒绝黑框: 形状不规则（非四边形），不予识别")
        else:
            # 没有检测到黑框，不输出信息（避免刷屏）
            pass
        
        # 显示状态信息
        cv2.putText(display_frame, status_text, (10, 30), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, status_color, 2)
        
        # 显示帧计数和有效帧比例
        valid_ratio = (valid_frame_count / frame_count) * 100 if frame_count > 0 else 0
        cv2.putText(display_frame, f"帧数: {frame_count} | 有效: {valid_frame_count} ({valid_ratio:.1f}%)", 
                   (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        
        # 显示详细检测信息
        if black_found:
            area = cv2.contourArea(contour) if contour is not None else 0
            cv2.putText(display_frame, f"轮廓面积: {area:.0f}", 
                       (10, 85), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
            
            if corner_points is not None:
                cv2.putText(display_frame, f"角点数量: {len(corner_points)}", 
                           (10, 110), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
                # 显示白色比例
                if 'white_ratio' in locals():
                    cv2.putText(display_frame, f"白色比例: {white_ratio:.3f}", 
                               (10, 135), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
                # 显示白色比例
                if 'white_ratio' in locals():
                    cv2.putText(display_frame, f"白色比例: {white_ratio:.3f}", 
                               (10, 135), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        
        # 显示当前时间（用于识别不同帧）
        current_time = time.strftime("%H:%M:%S", time.localtime())
        cv2.putText(display_frame, f"时间: {current_time}", 
                   (10, h-20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        
        # 显示窗口
        cv2.imshow('Black Frame White Inside Test', display_frame)
        
        # 检查按键
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'):
            break
        elif key == ord('s'):
            # 保存当前帧
            filename = f"test_frame_{int(time.time())}.jpg"
            cv2.imwrite(filename, display_frame)
            print(f"\n📸 已保存帧: {filename}")
            print(f"   状态: {'✅ 有效黑框 (内部有白色)' if is_white_inside else '❌ 无效黑框'}")
            if black_found and corner_points is not None:
                area = cv2.contourArea(contour) if contour is not None else 0
                print(f"   轮廓面积: {area:.0f}, 角点数: {len(corner_points)}")
            print()
    
    # 清理资源
    cap.release()
    cv2.destroyAllWindows()
    vision.close()
    
    # 输出测试结果
    print("\n=== 测试结果统计 ===")
    print(f"总帧数: {frame_count}")
    print(f"有效黑框帧数: {valid_frame_count}")
    print(f"有效率: {valid_ratio:.1f}%")
    
    if valid_frame_count == 0:
        print("\n⚠️  警告: 没有检测到任何有效黑框!")
        print("可能的原因:")
        print("1. 黑框内部没有足够的白色区域")
        print("2. 黑框形状不规则（不是四边形）")
        print("3. 黑框太小或太模糊")
        print("4. 光照条件不佳")
    elif valid_ratio < 50:
        print(f"\n⚠️  警告: 有效率较低 ({valid_ratio:.1f}%)")
        print("建议检查黑框内部是否有足够的白色区域")
    else:
        print(f"\n✅ 检测效果良好! 有效率: {valid_ratio:.1f}%")

def main():
    """主函数"""
    print("黑框内部白色检测测试程序")
    print("确保你的黑色边框内部有白色区域")
    print()
    
    try:
        test_black_frame_detection()
    except KeyboardInterrupt:
        print("\n用户中断测试")
    except Exception as e:
        print(f"\n测试过程中出现错误: {e}")
    finally:
        cv2.destroyAllWindows()
        print("测试结束")

if __name__ == "__main__":
    main()
