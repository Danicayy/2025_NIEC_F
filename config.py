# -*- coding: utf-8 -*-
"""
配置文件 - 所有可调参数都放在这里
"""

# =================== 串口通信配置 ===================
UART_CONFIG = {
    'port': '/dev/serial0',  # 树莓派默认串口，Windows可能是'COM3'等
    'baudrate': 115200,
    'timeout': 1.5,          # 增加超时时间，防止通信不稳定
    'max_retry': 3,
    'send_interval': 0.2,    # 发送间隔(秒)，增大间隔降低通信频率
    'ack_timeout': 1.5,      # 增加ACK等待时间，提高通信稳定性
}


# =================== 摄像头配置 ===================
CAMERA_CONFIG = {
    'camera_index': 0,
    'width': 320,           # 分辨率宽度
    'height': 240,          # 分辨率高度
    'fps': 15,              # 降低FPS以提高流畅度
    'buffer_size': 0,       # 禁用缓冲区以减少延迟
    'auto_exposure': False,
    'exposure_value': 100,  # 曝光值，可根据环境光调整
    'fourcc': 'MJPG',       # 使用MJPG编码提高性能
}

# =================== 激光校正配置 ===================
# LASER_CALIBRATION = {
#     'enable_calibration': True,     # 启用激光校正
#     'offset_distance': 339.4378,      # 激光偏移距离（像素）
#     'offset_angle': 29.7915,        # 激光偏移角度（度，从水平向上为正）
#     'offset_position': 'right_up',  # 校正后目标中心应在右上角
#     'description': '激光位于屏幕中心左下角，校正后目标中心应位于右上角相应位置'
# }

# =================== 视觉识别配置 ===================
VISION_CONFIG = {
    # 黑色检测参数 (多阈值和自适应检测)
    'black_detection': {
        # 检测方法选择
        'detection_method': 'multi_threshold',  # 检测方法: 'fixed', 'multi_threshold', 'adaptive'
        
        # 多阈值HSV检测参数 - 适配不同光线条件
        'multi_threshold': {
            'enabled': True,                  # 启用多阈值检测
            'thresholds': [
                # 暗光环境 - 宽松阈值
                {
                    'hsv_lower': [0, 0, 0],      
                    'hsv_upper': [180, 255, 80],
                    'weight': 1.0
                },
                # 标准环境 - 中等阈值
                {
                    'hsv_lower': [0, 0, 0],      
                    'hsv_upper': [180, 200, 70], 
                    'weight': 1.2
                },
                # 强光环境 - 严格阈值
                {
                    'hsv_lower': [0, 0, 0],      
                    'hsv_upper': [180, 150, 50], 
                    'weight': 0.8
                }
            ],
            'threshold_selection': 'best_score',  # 阈值选择方法: 'union', 'intersection', 'best_score'
        },
        
        # 自适应阈值参数
        'adaptive': {
            'enabled': True,                   # 启用自适应阈值
            'block_size': 11,                  # 自适应阈值块大小 (必须是奇数)
            'c_value': 2,                      # 自适应阈值常数C值
            'adaptive_method': 'gaussian',     # 自适应方法: 'mean' 或 'gaussian'
            'weight': 0.8,                     # 自适应结果权重
        },
        
        # 基础区域参数
        'min_area': 25,                        # 最小黑色区域面积
        'max_area': 25000,                     # 最大黑色区域面积
        'morph_kernel_size': 3,                # 形态学操作核大小
        'morph_iterations': 1,                 # 形态学操作迭代次数
        
        # 灰度检测参数
        'enable_gray_detection': True,         # 启用灰度检测用于辅助识别
        'gray_threshold': 60,                  # 灰度阈值（0-255，越小越严格）
        'gray_max_threshold': 255,             # 灰度最大阈值
        'gray_blur_kernel': 3,                 # 灰度图像模糊核大小
        'gray_adaptive': {
            'enabled': True,                   # 启用自适应灰度阈值
            'block_size': 11,                  # 自适应块大小
            'c_value': 2,                      # 常数C值
        },
        
        # 联合分割参数
        'fusion_method': 'weighted',           # 融合方法：'or'(或), 'and'(与), 'weighted'(加权), 'voting'(投票)
        'hsv_weight': 0.5,                     # HSV检测权重
        'adaptive_weight': 0.3,                # 自适应检测权重
        'gray_weight': 0.2,                    # 灰度检测权重
        'min_overlap_ratio': 0.3,              # 最小重叠比例
        'voting_threshold': 2,                 # 投票阈值 (当使用'voting'融合方法)
        
        # 环境光线自动适应
        'auto_light_adaptation': {
            'enabled': True,                   # 启用光线自动适应
            'detection_interval': 20,          # 光线检测间隔 (帧数)
            'light_regions': [                 # 用于检测光线条件的图像区域
                {'x': 0, 'y': 0, 'width': 40, 'height': 40},          # 左上
                {'x': 280, 'y': 0, 'width': 40, 'height': 40},        # 右上
                {'x': 0, 'y': 200, 'width': 40, 'height': 40},        # 左下
                {'x': 280, 'y': 200, 'width': 40, 'height': 40}       # 右下
            ],
            'light_threshold_bright': 150,     # 明亮环境阈值
            'light_threshold_dark': 80,        # 暗环境阈值
        },

        # 后处理参数
        'enable_edge_enhancement': True,       # 启用边缘增强以改善识别效果
        'edge_kernel_size': 3,                 # 边缘检测核大小
        'noise_filter_size': 2,                # 噪声过滤大小
    },
    
    # 黑框检测参数 - 针对A4纸边缘黑色胶带
    'black_frame_detection': {
        # 基础检测参数
        'detection_method': 'edge_based',    # 检测方法：'edge_based' 基于边缘检测

        # 四边形近似参数 - 适配320x240分辨率
        'polygon_epsilon_ratio': 0.001,       # 多边形近似精度比例 (增加以适应低分辨率)
        'require_quadrilateral': True,       # 是否严格要求四边形
        'min_polygon_sides': 4,              # 最少多边形边数
        'max_polygon_sides': 4,              # 最多多边形边数
        'min_edge_length': 5,               # 最小边缘长度（像素）- 适应320x240分辨率
        'max_gap_length': 3,                # 允许的最大间隙长度
        'edge_thickness_min': 1.0,          # 边缘最小厚度
        'edge_thickness_max': 12,           # 边缘最大厚度

        # Canny边缘检测参数
        'canny_low_threshold': 30,           # Canny低阈值
        'canny_high_threshold': 120,         # Canny高阈值
        'gaussian_blur_kernel': 3,           # 高斯模糊核大小
        
        # 直线检测参数（Hough变换）
        'hough_rho': 1,                      # 距离分辨率
        'hough_theta': 0.017453,             # 角度分辨率（π/180）
        'hough_threshold': 15,               # 累积阈值
        'hough_min_line_length': 3,         # 最小直线长度
        'hough_max_line_gap': 2,            # 最大直线间隙
        
        # 边框判断参数
        'parallel_tolerance': 10,            # 平行线角度容差（度）
        'perpendicular_tolerance': 15,       # 垂直线角度容差（度）
        'min_frame_segments': 2,             # 最少边框段数
        'frame_continuity_check': True,      # 是否检查边框连续性
        
        # 像素计数参数
        'pixel_count_method': 'region_based', # 像素计数方法
        'sample_region_size': 5,            # 采样区域大小
        'edge_buffer_zone': 3,               # 边缘缓冲区大小
        'black_pixel_threshold': 0.3,       # 黑色像素比例阈值
        
        # 方向探测参数
        'direction_probe_distance': 5,      # 方向探测距离（像素）
        'direction_probe_width': 3,          # 方向探测宽度
        'pixel_change_threshold': 0.1,      # 像素变化阈值
    },
    
    
    # 显示配置
    'display': {
        'show_debug_windows': True,     # 是否显示调试窗口
        'draw_contours': True,          # 是否绘制轮廓
        'draw_centers': True,           # 是否绘制中心点
        'text_color': (0, 255, 0),      # 文本颜色 (BGR)
        'contour_color': (255, 0, 0),   # 轮廓颜色 (BGR)
        'center_color': (0, 0, 255),    # 中心点颜色 (BGR)
        'line_thickness': 1,            # 线条粗细
    },
    
    # 对齐配置
    'alignment': {
        'center_tolerance_x': 5,        # X方向对齐容差（像素）
        'center_tolerance_y': 5,        # Y方向对齐容差（像素）
    }
}

# =================== 控制逻辑配置 ===================
CONTROL_CONFIG = {
    # 对齐精度
    'alignment': {
        'center_tolerance_x': 5,    # X方向对齐容差（像素）
        'center_tolerance_y': 5,    # Y方向对齐容差（像素）
        'max_offset': 99,           # 最大偏移量限制
    },

    # 搜索配置
    # 'search': {
    #     'rotation_angle_large': 15,     # 大角度旋转（度）
    #     'rotation_angle_small': 5,      # 小角度旋转（度）
    #     'max_search_cycles': 24,        # 最大搜索周期数 (360/15 = 24)
    #     'search_direction_priority': 'right',  # 优先搜索方向: 'left' 或 'right'
    },
    
    #模式配置
    # 'mode1': {
    #     'enable_fine_adjustment': True,   # 是否启用精细调整
    #     'laser_on_delay': 0.5,           # 激光开启延迟(秒)
    #     'laser_duration': 2.0,           # 激光照射持续时间(秒)
    # },
    
    # 'mode2': {
    #     'move_speed': 50,               # 移动速度
    #     'tracking_frequency': 10,       # 跟踪频率(Hz)
    #     'prediction_factor': 1.2,      # 运动预测系数
    # #     'max_tracking_distance': 200,  # 最大跟踪距离(像素)
    # }
# }

# =================== 命令码配置 ===================
COMMAND_CODES = {
    # 基础控制命令
    'stop': 300002,           # 停车指令
    'move_forward': 300001,   # 前进指令

    
    # 激光控制命令
    'laser_on': 400001,       # 打开激光
    'laser_off': 400002,      # 关闭激光
    
    # 舵机控制命令
    'servo_left': 500001,     # 舵机左转
    'servo_right': 500002,    # 舵机右转
    # 'servo_center': 500003,   # 舵机回中
    
    # 系统命令
    'system_reset': 900001,   # 系统复位
    'get_status': 900002,     # 获取状态
    

}

# =================== 调试配置 ===================
DEBUG_CONFIG = {
    'enable_console_output': True,      # 启用控制台输出
    'enable_file_logging': False,      # 启用文件日志
    'log_level': 'INFO',               # 日志级别: DEBUG, INFO, WARNING, ERROR
    'log_file_path': './targeting_system.log',  # 日志文件路径
    'save_debug_images': False,        # 是否保存调试图像
    'debug_image_path': './debug_images/',  # 调试图像保存路径
}

# =================== 系统配置 ===================
SYSTEM_CONFIG = {
    'main_loop_fps': 30,               # 降低主循环帧率以降低系统负载
    'processing_skip_frames': 3,       # 增加跳帧处理：每3帧处理一次以降低处理频率
    'status_report_interval': 5.0,     # 状态报告间隔(秒)
    'emergency_stop_enabled': True,    # 紧急停止功能
    'auto_recovery_enabled': True,     # 自动恢复功能
    'max_continuous_errors': 5,        # 最大连续错误次数
    'comm_throttle_enabled': True,     # 启用通信频率限制
    'comm_min_interval': 0.08,           # 最小通信间隔(秒)
    'queue_processing_interval': 0.08,  # 队列处理间隔(秒)
}

# =================== 硬件限制 ===================
HARDWARE_LIMITS = {
    # 'servo_angle_min': -90,     # 舵机最小角度
    # 'servo_angle_max': 90,      # 舵机最大角度
    'laser_max_duration': 10.0, # 激光最大持续时间(秒)
    'camera_timeout': 5.0,      # 摄像头超时时间(秒)
    'uart_timeout': 2.0,        # 增加串口通信超时时间(秒)
    'uart_reconnect_delay': 1.0, # 串口重连延迟(秒)
}
