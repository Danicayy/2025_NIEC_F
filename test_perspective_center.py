# -*- coding: utf-8 -*-
"""
黑色四边形边框中心检测测试
测试对角线交点方法 vs 边界框中心方法
"""

import cv2
import numpy as np
from black_propotion import VisionProcessor

class PerspectiveCenterTest:
    """黑色四边形边框中心检测测试类"""
    
    def __init__(self):
        self.vision = VisionProcessor()
        print("黑色四边形边框中心检测测试程序启动")

    def find_contour_diagonal_center(self, contour):
        """
        通过轮廓的对角线交点找中心
        适用于透视畸变的黑色四边形边框
        增强版：严格筛选四边形，处理多边形情况，确保是黑色
        """
        # 验证轮廓是否为黑色区域
        # 注意：这个验证已经在VisionProcessor中完成，这里假设传入的轮廓已经是黑色的
        
        # 获取轮廓的凸包
        hull = cv2.convexHull(contour)
        
        # 尝试不同的epsilon值来获得最好的四边形近似
        best_approx = None
        best_score = float('inf')  # 越接近4个点越好
        
        # 尝试多个epsilon值找到最佳四边形近似
        for eps_factor in [0.01, 0.02, 0.03, 0.04, 0.05]:
            epsilon = eps_factor * cv2.arcLength(hull, True)
            approx = cv2.approxPolyDP(hull, epsilon, True)
            
            # 计算与4的差距
            score = abs(len(approx) - 4)
            if score < best_score:
                best_score = score
                best_approx = approx
                
            # 如果已经得到四边形，可以提前退出
            if len(approx) == 4:
                best_approx = approx
                break
        
        approx = best_approx
        
        # 如果近似轮廓存在
        if approx is not None:
            points = approx.reshape(-1, 2)
            
            # 严格要求四边形
            if len(points) == 4:
                # 四边形：连接对角线
                center = self.find_quadrilateral_center(points)
                return center, points
            
            # 处理5或6边形情况 - 找到最重要的4个角点
            elif 5 <= len(points) <= 6:
                # 使用凸包再次近似，尝试获得更稳定的形状
                points_hull = cv2.convexHull(np.array(points))
                epsilon = 0.05 * cv2.arcLength(points_hull, True)
                approx_points = cv2.approxPolyDP(points_hull, epsilon, True)
                
                if len(approx_points) == 4:
                    # 成功获得四边形
                    points = approx_points.reshape(-1, 2)
                    center = self.find_quadrilateral_center(points)
                    return center, points
                else:
                    # 选择最重要的4个点 - 基于角度变化最大的点
                    reduced_points = self.reduce_to_quadrilateral(points)
                    if reduced_points is not None and len(reduced_points) == 4:
                        center = self.find_quadrilateral_center(reduced_points)
                        return center, reduced_points
            
            # 无法得到四边形，使用重心
            M = cv2.moments(approx)
            if M["m00"] != 0:
                cx = int(M["m10"] / M["m00"])
                cy = int(M["m01"] / M["m00"])
                return (cx, cy), points
        
        # 备用方案：使用轮廓重心
        M = cv2.moments(contour)
        if M["m00"] != 0:
            cx = int(M["m10"] / M["m00"])
            cy = int(M["m01"] / M["m00"])
            return (cx, cy), None
        
        return None, None
        
    def reduce_to_quadrilateral(self, points):
        """
        将具有多个点的多边形减少到四边形
        选择最可能构成四边形角点的4个点
        """
        if len(points) < 4:
            return None
            
        if len(points) == 4:
            return points
            
        # 计算点之间的角度变化，选择角度变化最大的点
        angles = []
        n = len(points)
        
        for i in range(n):
            prev_idx = (i - 1) % n
            next_idx = (i + 1) % n
            
            # 计算当前点与相邻点形成的向量
            vector1 = points[prev_idx] - points[i]
            vector2 = points[next_idx] - points[i]
            
            # 计算向量的角度
            angle1 = np.arctan2(vector1[1], vector1[0])
            angle2 = np.arctan2(vector2[1], vector2[0])
            
            # 计算角度差的绝对值
            angle_diff = abs(angle1 - angle2)
            if angle_diff > np.pi:
                angle_diff = 2 * np.pi - angle_diff
                
            # 存储角度变化和点索引
            angles.append((angle_diff, i))
        
        # 按角度变化降序排序
        angles.sort(reverse=True)
        
        # 选择角度变化最大的4个点
        selected_indices = [idx for _, idx in angles[:4]]
        selected_indices.sort()  # 确保点按原始顺序排列
        
        return points[selected_indices]

    def find_quadrilateral_center(self, points):
        """
        计算四边形对角线交点
        增强版：识别长边和短边，计算短边中点
        """
        # 按照顺序排列四个点
        # 找到左上、右上、右下、左下的点
        points = np.array(points)
        
        # 按y坐标排序，分为上下两组
        sorted_by_y = points[np.argsort(points[:, 1])]
        top_points = sorted_by_y[:2]
        bottom_points = sorted_by_y[2:]
        
        # 上面两个点按x坐标排序：左上、右上
        top_sorted = top_points[np.argsort(top_points[:, 0])]
        top_left, top_right = top_sorted[0], top_sorted[1]
        
        # 下面两个点按x坐标排序：左下、右下
        bottom_sorted = bottom_points[np.argsort(bottom_points[:, 0])]
        bottom_left, bottom_right = bottom_sorted[0], bottom_sorted[1]
        
        # 识别长边和短边
        top_edge_length = np.linalg.norm(top_right - top_left)
        bottom_edge_length = np.linalg.norm(bottom_right - bottom_left)
        left_edge_length = np.linalg.norm(bottom_left - top_left)
        right_edge_length = np.linalg.norm(bottom_right - top_right)
        
        # 计算各边的中点
        top_midpoint = (top_left + top_right) / 2
        bottom_midpoint = (bottom_left + bottom_right) / 2
        left_midpoint = (top_left + bottom_left) / 2
        right_midpoint = (top_right + bottom_right) / 2
        
        # 保存边长和中点信息，用于后续分析
        self.edge_info = {
            'top': {'length': top_edge_length, 'midpoint': top_midpoint},
            'bottom': {'length': bottom_edge_length, 'midpoint': bottom_midpoint},
            'left': {'length': left_edge_length, 'midpoint': left_midpoint},
            'right': {'length': right_edge_length, 'midpoint': right_midpoint}
        }
        
        # 找出最短的边
        edges = [
            ('top', top_edge_length),
            ('bottom', bottom_edge_length),
            ('left', left_edge_length),
            ('right', right_edge_length)
        ]
        edges.sort(key=lambda x: x[1])
        self.shortest_edge = edges[0][0]
        self.longest_edge = edges[-1][0]
        
        # 计算对角线交点
        intersection = self.line_intersection(
            top_left, bottom_right,
            top_right, bottom_left
        )
        
        # 保存结果供外部使用
        self.corner_points = {
            'top_left': top_left, 
            'top_right': top_right,
            'bottom_left': bottom_left, 
            'bottom_right': bottom_right
        }
        
        return intersection

    def line_intersection(self, p1, p2, p3, p4):
        """
        计算两条直线的交点
        p1, p2定义第一条直线
        p3, p4定义第二条直线
        """
        x1, y1 = p1
        x2, y2 = p2
        x3, y3 = p3
        x4, y4 = p4
        
        denom = (x1-x2)*(y3-y4) - (y1-y2)*(x3-x4)
        if abs(denom) < 1e-10:
            # 平行线，返回中点
            return ((x1+x2+x3+x4)/4, (y1+y2+y3+y4)/4)
        
        t = ((x1-x3)*(y3-y4) - (y1-y3)*(x3-x4)) / denom
        
        x = x1 + t*(x2-x1)
        y = y1 + t*(y2-y1)
        
        return (int(x), int(y))

    def test_perspective_center_detection(self):
        """测试透视畸变下的黑色四边形边框中心检测"""
        print("开始黑色四边形边框中心检测测试...")
        print("按 'q' 退出, 按 's' 切换检测方法")
        
        # 打开摄像头
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            print("无法打开摄像头")
            return False
        
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
        
        use_diagonal_method = True  # 切换检测方法
        
        while True:
            ret, frame = cap.read()
            if not ret:
                print("无法读取摄像头帧")
                break
            
            # 使用VisionProcessor检测黑框 - 该类已经实现了黑色区域的筛选
            results = self.vision.process_frame_for_targeting(frame)
            
            display_frame = frame.copy()
            
            # 增加窗口标题说明，明确是黑色四边形边框检测
            title = 'Black Frame Detection - Perspective Center'
            
            if results['black_found'] and 'contour' in results:
                contour = results['contour']
                
                # 方法1：原始边界框中心
                bbox_center = results['black_center']
                
                # 方法2：对角线交点中心
                diagonal_center, corner_points = self.find_contour_diagonal_center(contour)
                
                # 绘制轮廓
                cv2.drawContours(display_frame, [contour], -1, (0, 255, 0), 2)
                
                # 绘制角点
                if corner_points is not None:
                    for i, point in enumerate(corner_points):
                        cv2.circle(display_frame, tuple(point), 5, (255, 0, 255), -1)
                        cv2.putText(display_frame, str(i), tuple(point + [10, 10]), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 255), 1)
                
                # 绘制两种中心点
                if bbox_center:
                    cv2.circle(display_frame, bbox_center, 8, (0, 0, 255), 2)  # 红色：边界框中心
                    cv2.putText(display_frame, "BBox Center", 
                               (bbox_center[0] + 15, bbox_center[1] - 15), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1)
                
                if diagonal_center:
                    cv2.circle(display_frame, diagonal_center, 8, (255, 255, 0), 2)  # 黄色：对角线中心
                    cv2.putText(display_frame, "Diagonal Center", 
                               (diagonal_center[0] + 15, diagonal_center[1] + 15), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 1)
                    
                    # 获取屏幕中心线
                    h, w = frame.shape[:2]
                    vertical_center_x = w // 2
                    
                    # 计算对角线中心到屏幕中心线的偏移
                    if diagonal_center:
                        offset_x = diagonal_center[0] - vertical_center_x
                        # 绘制从中心到竖直中线的连线（青色）
                        cv2.line(display_frame, (vertical_center_x, diagonal_center[1]), 
                                diagonal_center, (255, 255, 0), 2)
                        cv2.putText(display_frame, f"Offset X: {offset_x}", 
                                   (10, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 1)
                    
                    # 绘制对角线
                    if corner_points is not None and len(corner_points) == 4:
                        # 绘制对角线
                        if hasattr(self, 'corner_points'):
                            top_left = self.corner_points['top_left']
                            top_right = self.corner_points['top_right']
                            bottom_left = self.corner_points['bottom_left']
                            bottom_right = self.corner_points['bottom_right']
                            
                            cv2.line(display_frame, tuple(top_left.astype(int)), 
                                    tuple(bottom_right.astype(int)), (255, 255, 0), 1)
                            cv2.line(display_frame, tuple(top_right.astype(int)), 
                                    tuple(bottom_left.astype(int)), (255, 255, 0), 1)
                
                # 显示两种方法的差异
                if bbox_center and diagonal_center:
                    diff_x = abs(bbox_center[0] - diagonal_center[0])
                    diff_y = abs(bbox_center[1] - diagonal_center[1])
                    cv2.putText(display_frame, f"Diff: ({diff_x}, {diff_y})", 
                               (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            
            # 显示屏幕中心十字
            h, w = frame.shape[:2]
            center_x, center_y = w // 2, h // 2
            cv2.line(display_frame, (center_x-15, center_y), (center_x+15, center_y), (255, 255, 255), 2)
            cv2.line(display_frame, (center_x, center_y-15), (center_x, center_y+15), (255, 255, 255), 2)
            
            # 显示屏幕竖直中线（青色）
            vertical_center_x = w // 2
            cv2.line(display_frame, (vertical_center_x, 0), (vertical_center_x, h), (255, 255, 0), 1)
            
            # 显示当前方法和模式
            method_text = "Method: Diagonal Center" if use_diagonal_method else "Method: BBox Center"
            cv2.putText(display_frame, method_text, (10, 30), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
            
            # 标题中标明黑色四边形检测
            cv2.putText(display_frame, "Black Quadrilateral Frame Detection", (10, 210), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
            
            # 显示帮助信息
            help_text = "q:退出 s:切换方法"
            cv2.putText(display_frame, help_text, (10, h-10), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)
            
            cv2.imshow(title, display_frame)
            
            # 检查按键
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                break
            elif key == ord('s'):
                use_diagonal_method = not use_diagonal_method
                print(f"切换到: {'对角线中心' if use_diagonal_method else '边界框中心'}")
        
        cap.release()
        cv2.destroyAllWindows()
        print("测试完成")
        return True

if __name__ == "__main__":
    tester = PerspectiveCenterTest()
    tester.test_perspective_center_detection()
