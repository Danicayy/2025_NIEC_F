# -*- coding: utf-8 -*-
"""
测试更新后的black_propotion.py对角线中心检测
"""

import cv2
from black_propotion import VisionProcessor

def test_updated_diagonal_detection():
    """测试更新后的对角线中心检测"""
    print("测试更新后的对角线中心检测...")
    print("按 'q' 退出")
    
    # 初始化视觉处理器
    vision = VisionProcessor()
    
    # 打开摄像头
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("无法打开摄像头")
        return False
    
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
    
    while True:
        ret, frame = cap.read()
        if not ret:
            print("无法读取摄像头帧")
            break
        
        # 使用更新后的检测方法
        results = vision.process_frame_for_targeting(frame)
        
        # 绘制检测结果
        display_frame = vision.draw_detection_results(frame, results)
        
        # 在控制台显示检测信息
        if results['black_found']:
            center_method = results.get('center_method', 'unknown')
            center = results['black_center']
            offset = results.get('offset_to_center', (0, 0))
            print(f"检测方法: {center_method}, 中心: {center}, 偏移: {offset}")
        
        cv2.imshow('Updated Diagonal Detection Test', display_frame)
        
        # 检查退出键
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
    
    cap.release()
    cv2.destroyAllWindows()
    print("测试完成")
    return True

if __name__ == "__main__":
    test_updated_diagonal_detection()
