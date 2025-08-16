# -*- coding: utf-8 -*-
"""
简化的视觉处理模块 - 专注于黑框中心定位，优化性能
"""

import cv2
import numpy as np
from config import VISION_CONFIG

class VisionProcessor:
    """简化的视觉处理器 - 只做黑框中心定位"""
    
    def __init__(self):
        self.config = VISION_CONFIG
        print("VisionProcessor初始化 - 黑框中心定位模式")

    def detect_black_regions(self, frame):
        """
        改进的黑色区域检测 - 支持多阈值和自适应检测方法
        """
        black_config = self.config['black_detection']
        detection_method = black_config.get('detection_method', 'fixed')
        
        # 转换到HSV色彩空间
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        # 转换到灰度图
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        # 高斯模糊处理
        gray_blur = cv2.GaussianBlur(gray, (black_config.get('gray_blur_kernel', 3), 
                                           black_config.get('gray_blur_kernel', 3)), 0)
        
        # 初始化最终掩码
        final_mask = None
        
        # 1. HSV多阈值检测
        if detection_method == 'multi_threshold' or detection_method == 'fixed':
            hsv_masks = []
            multi_threshold_config = black_config.get('multi_threshold', {})
            
            if multi_threshold_config.get('enabled', False):
                # 获取多组阈值
                thresholds = multi_threshold_config.get('thresholds', [])
                selection_method = multi_threshold_config.get('threshold_selection', 'best_score')
                
                # 应用每组阈值
                for threshold in thresholds:
                    lower_black = np.array(threshold.get('hsv_lower', [0, 0, 0]))
                    upper_black = np.array(threshold.get('hsv_upper', [180, 255, 80]))
                    weight = threshold.get('weight', 1.0)
                    
                    # 创建当前阈值的掩码
                    mask = cv2.inRange(hsv, lower_black, upper_black)
                    hsv_masks.append({'mask': mask, 'weight': weight})
                
                # 合并多阈值掩码
                if selection_method == 'union':  # 取并集
                    combined_mask = np.zeros_like(hsv_masks[0]['mask'])
                    for mask_data in hsv_masks:
                        combined_mask = cv2.bitwise_or(combined_mask, mask_data['mask'])
                    hsv_mask = combined_mask
                    
                elif selection_method == 'intersection':  # 取交集
                    combined_mask = np.ones_like(hsv_masks[0]['mask']) * 255
                    for mask_data in hsv_masks:
                        combined_mask = cv2.bitwise_and(combined_mask, mask_data['mask'])
                    hsv_mask = combined_mask
                    
                else:  # best_score - 选择得分最高的掩码
                    # 这里简单用非零像素数量作为得分计算因子
                    best_score = -1
                    best_mask = None
                    
                    for mask_data in hsv_masks:
                        mask = mask_data['mask']
                        weight = mask_data['weight']
                        # 计算得分: 非零像素数量 * 权重
                        score = np.count_nonzero(mask) * weight
                        if score > best_score:
                            best_score = score
                            best_mask = mask
                    
                    hsv_mask = best_mask if best_mask is not None else hsv_masks[0]['mask']
            else:
                # 使用固定阈值
                lower_black = np.array(black_config.get('hsv_lower', [0, 0, 0]))
                upper_black = np.array(black_config.get('hsv_upper', [180, 255, 80]))
                hsv_mask = cv2.inRange(hsv, lower_black, upper_black)
                
            # 保存HSV掩码用于后续融合
            final_mask = hsv_mask
        
        # 2. 自适应阈值检测
        adaptive_mask = None
        adaptive_config = black_config.get('adaptive', {})
        if adaptive_config.get('enabled', False):
            # 获取自适应阈值参数
            block_size = adaptive_config.get('block_size', 11)
            c_value = adaptive_config.get('c_value', 2)
            adaptive_method = adaptive_config.get('adaptive_method', 'gaussian')
            
            # 应用自适应阈值
            if adaptive_method == 'gaussian':
                adaptive_thresh = cv2.adaptiveThreshold(
                    gray_blur, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
                    cv2.THRESH_BINARY_INV, block_size, c_value
                )
            else:  # 'mean'
                adaptive_thresh = cv2.adaptiveThreshold(
                    gray_blur, 255, cv2.ADAPTIVE_THRESH_MEAN_C, 
                    cv2.THRESH_BINARY_INV, block_size, c_value
                )
            
            adaptive_mask = adaptive_thresh
            
            # 如果HSV掩码为空，则使用自适应掩码
            if final_mask is None:
                final_mask = adaptive_mask
        
        # 3. 灰度阈值检测
        gray_mask = None
        if black_config.get('enable_gray_detection', False):
            # 标准灰度阈值
            gray_threshold = black_config.get('gray_threshold', 60)
            gray_max_threshold = black_config.get('gray_max_threshold', 255)
            _, standard_gray_mask = cv2.threshold(gray_blur, gray_threshold, 
                                                 gray_max_threshold, cv2.THRESH_BINARY_INV)
            
            # 自适应灰度阈值
            gray_adaptive_config = black_config.get('gray_adaptive', {})
            if gray_adaptive_config.get('enabled', False):
                block_size = gray_adaptive_config.get('block_size', 11)
                c_value = gray_adaptive_config.get('c_value', 2)
                
                adaptive_gray_mask = cv2.adaptiveThreshold(
                    gray_blur, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
                    cv2.THRESH_BINARY_INV, block_size, c_value
                )
                
                # 结合标准灰度和自适应灰度
                gray_mask = cv2.bitwise_or(standard_gray_mask, adaptive_gray_mask)
            else:
                gray_mask = standard_gray_mask
            
            # 如果之前的掩码为空，则使用灰度掩码
            if final_mask is None:
                final_mask = gray_mask
        
        # 4. 融合不同检测方法的结果
        if final_mask is not None and (adaptive_mask is not None or gray_mask is not None):
            fusion_method = black_config.get('fusion_method', 'weighted')
            
            if fusion_method == 'or':  # 取并集
                if adaptive_mask is not None:
                    final_mask = cv2.bitwise_or(final_mask, adaptive_mask)
                if gray_mask is not None:
                    final_mask = cv2.bitwise_or(final_mask, gray_mask)
                    
            elif fusion_method == 'and':  # 取交集
                min_overlap_ratio = black_config.get('min_overlap_ratio', 0.3)
                if adaptive_mask is not None:
                    final_mask = cv2.bitwise_and(final_mask, adaptive_mask)
                if gray_mask is not None:
                    final_mask = cv2.bitwise_and(final_mask, gray_mask)
                    
            elif fusion_method == 'voting':  # 投票机制
                voting_threshold = black_config.get('voting_threshold', 2)
                voting_mask = np.zeros_like(final_mask)
                
                # 计数每个检测方法的贡献
                vote_count = np.zeros_like(final_mask)
                if final_mask is not None:  # HSV掩码
                    vote_count[final_mask > 0] += 1
                if adaptive_mask is not None:
                    vote_count[adaptive_mask > 0] += 1
                if gray_mask is not None:
                    vote_count[gray_mask > 0] += 1
                
                # 应用投票阈值
                voting_mask[vote_count >= voting_threshold] = 255
                final_mask = voting_mask
                
            else:  # 'weighted' - 加权融合
                hsv_weight = black_config.get('hsv_weight', 0.5)
                adaptive_weight = black_config.get('adaptive_weight', 0.3)
                gray_weight = black_config.get('gray_weight', 0.2)
                
                # 初始化加权掩码
                weighted_mask = np.zeros_like(final_mask, dtype=np.float32)
                
                # 累加各掩码的权重贡献
                weight_sum = 0
                if final_mask is not None:  # HSV掩码
                    weighted_mask += final_mask.astype(np.float32) * hsv_weight
                    weight_sum += hsv_weight
                if adaptive_mask is not None:
                    weighted_mask += adaptive_mask.astype(np.float32) * adaptive_weight
                    weight_sum += adaptive_weight
                if gray_mask is not None:
                    weighted_mask += gray_mask.astype(np.float32) * gray_weight
                    weight_sum += gray_weight
                
                # 归一化并二值化
                if weight_sum > 0:
                    weighted_mask /= weight_sum
                    final_mask = np.where(weighted_mask > 127, 255, 0).astype(np.uint8)
        
        # 5. 形态学处理
        kernel_size = black_config.get('morph_kernel_size', 3)
        iterations = black_config.get('morph_iterations', 1)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (kernel_size, kernel_size))
        final_mask = cv2.morphologyEx(final_mask, cv2.MORPH_CLOSE, kernel, iterations=iterations)
        
        # 边缘增强（可选）
        if black_config.get('enable_edge_enhancement', False):
            edge_kernel_size = black_config.get('edge_kernel_size', 3)
            edges = cv2.Canny(gray_blur, 50, 150, apertureSize=edge_kernel_size)
            final_mask = cv2.bitwise_or(final_mask, edges)
            
            # 再次闭运算，确保边缘连接到区域
            final_mask = cv2.morphologyEx(final_mask, cv2.MORPH_CLOSE, kernel, iterations=1)
        
        # 6. 查找轮廓
        contours, _ = cv2.findContours(final_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        # 7. 过滤轮廓 - 只保留合适的轮廓
        valid_contours = []
        min_area = black_config.get('min_area', 25)
        max_area = black_config.get('max_area', 25000)
        
        for contour in contours:
            area = cv2.contourArea(contour)
            if min_area <= area <= max_area:
                valid_contours.append(contour)
        
        # 8. 环境光线自适应（可选，影响下一帧处理）
        auto_light_config = black_config.get('auto_light_adaptation', {})
        if auto_light_config.get('enabled', False):
            # 检测环境光线条件
            self._detect_light_conditions(frame, auto_light_config)
        
        return valid_contours
    
    def calculate_offset_to_center(self, target_point, frame_shape):
        """计算目标点与屏幕中心的偏移量"""
        frame_height, frame_width = frame_shape[:2]
        screen_center = (frame_width // 2, frame_height // 2)
        
        offset_x = target_point[0] - screen_center[0]
        offset_y = target_point[1] - screen_center[1]
        
        return (offset_x, offset_y)
    
    def _detect_light_conditions(self, frame, light_config):
        """
        检测环境光线条件，用于自适应调整阈值
        """
        # 从帧计数判断是否需要执行光线检测
        if not hasattr(self, '_frame_count'):
            self._frame_count = 0
            self._current_light_condition = 'normal'  # 默认光线条件
        
        self._frame_count += 1
        detection_interval = light_config.get('detection_interval', 20)
        
        # 每隔指定帧数检测一次光线
        if self._frame_count % detection_interval != 0:
            return
        
        # 获取光线检测区域
        light_regions = light_config.get('light_regions', [])
        if not light_regions:
            # 默认使用四个角落区域
            h, w = frame.shape[:2]
            light_regions = [
                {'x': 0, 'y': 0, 'width': 40, 'height': 40},          # 左上
                {'x': w-40, 'y': 0, 'width': 40, 'height': 40},       # 右上
                {'x': 0, 'y': h-40, 'width': 40, 'height': 40},       # 左下
                {'x': w-40, 'y': h-40, 'width': 40, 'height': 40}     # 右下
            ]
        
        # 转换为灰度图以评估亮度
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # 计算所有区域的平均亮度
        brightness_values = []
        for region in light_regions:
            x, y = region.get('x', 0), region.get('y', 0)
            w, h = region.get('width', 40), region.get('height', 40)
            
            # 确保区域在图像范围内
            x = max(0, min(x, frame.shape[1] - 1))
            y = max(0, min(y, frame.shape[0] - 1))
            w = min(w, frame.shape[1] - x)
            h = min(h, frame.shape[0] - y)
            
            if w > 0 and h > 0:
                roi = gray[y:y+h, x:x+w]
                avg_brightness = np.mean(roi)
                brightness_values.append(avg_brightness)
        
        # 计算整体平均亮度
        if brightness_values:
            avg_brightness = np.mean(brightness_values)
            
            # 根据亮度判断光线条件
            light_threshold_bright = light_config.get('light_threshold_bright', 150)
            light_threshold_dark = light_config.get('light_threshold_dark', 80)
            
            if avg_brightness > light_threshold_bright:
                new_condition = 'bright'
            elif avg_brightness < light_threshold_dark:
                new_condition = 'dark'
            else:
                new_condition = 'normal'
                
            # 如果光线条件改变，打印日志
            if new_condition != self._current_light_condition:
                print(f"检测到光线条件变化: {self._current_light_condition} -> {new_condition} (亮度值: {avg_brightness:.1f})")
                self._current_light_condition = new_condition
    
    def process_frame_for_targeting(self, frame):
        """
        简化的帧处理流程
        """
        result = {
            'black_found': False,
            'black_center': None,
            'frame_completeness': 0.0,
            'offset_to_center': None,
            'is_centered': False,
            'black_bbox': None,
            'contour': None
        }
        
        # 检测黑色区域
        black_contours = self.detect_black_regions(frame)
        
        if not black_contours:
            return result
        
        result['black_found'] = True
        
        # 评估所有轮廓的质量，选择最佳的四边形轮廓
        # 按面积从大到小排序所有轮廓
        sorted_contours = sorted(black_contours, key=cv2.contourArea, reverse=True)
        contour_candidates = []
        
        for i, contour in enumerate(sorted_contours):
            area = cv2.contourArea(contour)
            # 只使用对角线交点方法计算中心
            diagonal_center, corner_points = self.find_contour_diagonal_center(contour)
            
            if diagonal_center and corner_points is not None and len(corner_points) == 4:
                # 计算形状质量分数
                quality_score = self.calculate_shape_quality_score(contour, corner_points)
                contour_candidates.append({
                    'contour': contour,
                    'center': diagonal_center,
                    'corners': corner_points,
                    'area': area,
                    'quality': quality_score,
                    'rank': i + 1
                })
                
                # 调试输出
                if i < 5:  # 只输出前5个最大的轮廓信息
                    print(f"轮廓{i+1}: 面积={area:.0f}, 质量分数={quality_score:.3f}")
        
        if not contour_candidates:
            # 如果所有轮廓都无法形成四边形，则认为没有找到有效的黑框
            result['black_found'] = False
            print("❌ 所有黑色轮廓都无法形成有效的四边形")
            return result
        
        # 按质量分数排序，选择最佳候选
        best_candidate = max(contour_candidates, key=lambda x: x['quality'])
        
        result['contour'] = best_candidate['contour']
        result['black_center'] = best_candidate['center']
        result['corner_points'] = best_candidate['corners']
        result['center_method'] = 'diagonal'
        
        if best_candidate['rank'] > 1:  # 如果不是最大的轮廓
            print(f"✅ 选择了第{best_candidate['rank']}大的轮廓作为最佳黑框（面积={best_candidate['area']:.0f}, 质量={best_candidate['quality']:.3f}）")
        else:
            print(f"✅ 选择了最大轮廓作为黑框（质量分数={best_candidate['quality']:.3f}）")
        
        # 计算偏移量
        if result['black_center']:
            offset = self.calculate_offset_to_center(result['black_center'], frame.shape)
            result['offset_to_center'] = offset
            
            # 判断是否居中
            tolerance = 10  # 像素容差
            result['is_centered'] = abs(offset[0]) < tolerance and abs(offset[1]) < tolerance
        
        return result

    def find_contour_diagonal_center(self, contour):
        """
        通过轮廓的对角线交点找中心
        适用于透视畸变的黑色四边形边框
        增强版：严格筛选四边形，处理多边形情况
        """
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

    def calculate_shape_quality_score(self, contour, corner_points):
        """
        计算形状质量分数，用于评估轮廓作为矩形的适合程度
        返回值越高表示越像标准矩形
        """
        if corner_points is None or len(corner_points) != 4:
            return 0.0
        
        # 1. 面积权重 (30%)
        area = cv2.contourArea(contour)
        area_score = min(area / 5000, 1.0)  # 面积越大越好，但不超过5000像素
        
        # 2. 矩形度 (40%) - 轮廓面积与最小外接矩形面积的比值
        rect = cv2.minAreaRect(contour)
        rect_area = rect[1][0] * rect[1][1]
        if rect_area > 0:
            rectangularity = area / rect_area
        else:
            rectangularity = 0.0
        
        # 3. 角度规整度 (30%) - 四个角接近90度的程度
        points = np.array(corner_points)
        angle_scores = []
        
        for i in range(4):
            p1 = points[i]
            p2 = points[(i+1)%4]
            p3 = points[(i+2)%4]
            
            # 计算角度
            v1 = p1 - p2
            v2 = p3 - p2
            
            cos_angle = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2))
            cos_angle = np.clip(cos_angle, -1.0, 1.0)
            angle = np.arccos(cos_angle)
            angle_deg = np.degrees(angle)
            
            # 角度越接近90度得分越高
            angle_score = 1.0 - abs(angle_deg - 90) / 90
            angle_scores.append(max(0, angle_score))
        
        avg_angle_score = np.mean(angle_scores)
        
        # 综合评分
        total_score = (area_score * 0.3 + rectangularity * 0.4 + avg_angle_score * 0.3)
        
        return total_score


    def find_quadrilateral_center(self, points):
        """
        计算四边形对角线交点
        """
        # 按照顺序排列四个点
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
        
        # 计算两条对角线的交点
        # 对角线1：左上到右下
        # 对角线2：右上到左下
        intersection = self.line_intersection(
            top_left, bottom_right,
            top_right, bottom_left
        )
        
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
            return (int((x1+x2+x3+x4)/4), int((y1+y2+y3+y4)/4))
        
        t = ((x1-x3)*(y3-y4) - (y1-y3)*(x3-x4)) / denom
        
        x = x1 + t*(x2-x1)
        y = y1 + t*(y2-y1)
        
        return (int(x), int(y))

    def draw_detection_results(self, frame, results):
        """绘制检测结果 - 包含基于A4比例的分析"""
        display_frame = frame.copy()
        
        # 绘制屏幕中心十字
        h, w = frame.shape[:2]
        center_x, center_y = w // 2, h // 2
        cv2.line(display_frame, (center_x-15, center_y), (center_x+15, center_y), (255, 255, 255), 2)
        cv2.line(display_frame, (center_x, center_y-15), (center_x, center_y+15), (255, 255, 255), 2)
        
        # 绘制黑色边框
        if results['black_found'] and 'contour' in results:
            # 绘制轮廓（绿色）
            cv2.drawContours(display_frame, [results['contour']], -1, (0, 255, 0), 2)
            
            # 绘制推算的完整矩形（蓝色）
            if 'full_rect_bounds' in results:
                full_x, full_y, full_w, full_h = results['full_rect_bounds']
                # 绘制完整矩形边界
                cv2.rectangle(display_frame, (full_x, full_y), (full_x + full_w, full_y + full_h), (255, 0, 0), 2)
                # 在矩形上方标注"完整矩形"
                cv2.putText(display_frame, "Full Rect", (full_x, full_y - 5), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 1)
            
            # 绘制黑框中心（红色）
            if results['black_center']:
                center = results['black_center']
                cv2.circle(display_frame, center, 8, (0, 0, 255), 2)
                cv2.circle(display_frame, center, 3, (0, 0, 255), -1)
                
                # 绘制连线（紫色）
                cv2.line(display_frame, (center_x, center_y), center, (255, 0, 255), 2)
                
                # 如果使用对角线方法，绘制角点和对角线
                if results.get('center_method') == 'diagonal' and 'corner_points' in results:
                    corner_points = results['corner_points']
                    if corner_points is not None and len(corner_points) == 4:
                        # 绘制角点
                        for i, point in enumerate(corner_points):
                            cv2.circle(display_frame, tuple(point), 5, (255, 0, 255), -1)
                            cv2.putText(display_frame, str(i), tuple(point + [10, 10]), 
                                       cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 0, 255), 1)
                        
                        # 绘制对角线
                        points = corner_points
                        sorted_by_y = points[np.argsort(points[:, 1])]
                        top_points = sorted_by_y[:2]
                        bottom_points = sorted_by_y[2:]
                        
                        top_sorted = top_points[np.argsort(top_points[:, 0])]
                        top_left, top_right = top_sorted[0], top_sorted[1]
                        
                        bottom_sorted = bottom_points[np.argsort(bottom_points[:, 0])]
                        bottom_left, bottom_right = bottom_sorted[0], bottom_sorted[1]
                        
                        # 绘制对角线（黄色）
                        cv2.line(display_frame, tuple(top_left), tuple(bottom_right), (0, 255, 255), 2)
                        cv2.line(display_frame, tuple(top_right), tuple(bottom_left), (0, 255, 255), 2)
        
        # 显示状态信息
        if results['black_found']:
            # 显示使用的检测方法
            cv2.putText(display_frame, f"Method: Diagonal Center", 
                       (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
            
            # 显示四边形角点数量
            if 'corner_points' in results and results['corner_points'] is not None:
                corner_count = len(results['corner_points'])
                cv2.putText(display_frame, f"Quadrilateral: {corner_count}/4 corners", 
                           (10, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
        else:
            cv2.putText(display_frame, "Frame: NOT FOUND (Need Quadrilateral)", 
                       (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        
        # 偏移量信息
        if results['offset_to_center']:
            offset_x, offset_y = results['offset_to_center']
            cv2.putText(display_frame, f"Offset: ({offset_x:+d}, {offset_y:+d})", 
                       (10, 75), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)
        
        # 居中状态
        if results['is_centered']:
            cv2.putText(display_frame, "STATUS: CENTERED", 
                       (10, 100), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
        
        return display_frame

    def is_target_aligned(self, results):
        """检查目标是否对齐"""
        return results.get('is_centered', False)

    def close(self):
        """关闭视觉处理器"""
        cv2.destroyAllWindows()
        print("视觉处理器已关闭")
