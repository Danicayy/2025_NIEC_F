# -*- coding: utf-8 -*-
"""
通信模块 - 处理与下位机的所有通信
整合了串口通信和命令处理功能
"""

import time
import queue
import threading
import serial
from config import UART_CONFIG, COMMAND_CODES, DEBUG_CONFIG


def debug_print(msg):
    """统一的调试输出函数"""
    if DEBUG_CONFIG['enable_console_output']:
        print(msg)


class UartSender:
    """串口发送器 - 封装底层串口通信功能"""
    
    def __init__(self, port, baudrate):
        # 串口参数
        self.port = port
        self.baudrate = baudrate
        self.ser = None
        
        # 连接状态
        self.is_connected = False
        self.last_connection_check = 0
        self.connection_check_interval = 5.0
        
        # 通信参数
        self.handshake_timeout = 1.5
        self.waiting_for_ack = False
        self.max_retries = 3
        self.connection_retry_count = 0
        self.max_connection_retries = 5
        
        # 统计信息
        self.sent_commands = 0
        self.confirmed_commands = 0
        self.failed_commands = 0
        self.last_offset_sent = None
        self.last_offset_confirmed = None
        # finish信号相关(已禁用)
        # self.finish_signal_received = False
        # self.last_finish_signal = None
        self.last_sent_data = None
        
        # 初始化串口
        self._connect_serial()
    
    def _connect_serial(self):
        """初始化或重新连接串口"""
        try:
            # 如果已经连接，先关闭
            if self.ser and self.ser.is_open:
                self.ser.close()
                time.sleep(0.5)
            
            # 创建新的串口连接
            self.ser = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                timeout=0.1,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                bytesize=serial.EIGHTBITS,
                xonxoff=False,
                rtscts=False,
                dsrdtr=False
            )
            
            # 清空缓冲区
            self.ser.flush()
            self.ser.reset_input_buffer()
            self.ser.reset_output_buffer()
            
            self.is_connected = True
            self.connection_retry_count = 0
            debug_print(f"✅ 串口连接成功: {self.port} @ {self.baudrate} baud")
            return True
            
        except Exception as e:
            self.is_connected = False
            self.connection_retry_count += 1
            debug_print(f"❌ 串口连接失败 (第{self.connection_retry_count}次尝试): {e}")
            
            if self.connection_retry_count >= self.max_connection_retries:
                debug_print(f"⚠️ 已达到最大重连次数({self.max_connection_retries})，请检查硬件连接")
            
            return False
    
    def check_connection(self, force_check=False):
        """检查并维护串口连接"""
        current_time = time.time()
        
        if force_check or (current_time - self.last_connection_check > self.connection_check_interval):
            self.last_connection_check = current_time
            
            if not self.is_connected or self.ser is None or not self.ser.is_open:
                debug_print("⚠️ 检测到串口连接断开，尝试重新连接...")
                return self._connect_serial()
            
            try:
                _ = self.ser.in_waiting
                return True
            except Exception as e:
                debug_print(f"⚠️ 串口连接异常: {e}")
                self.is_connected = False
                return self._connect_serial()
                
        return self.is_connected
    
    def reset_connection(self):
        """重置串口连接"""
        try:
            if self.ser and self.ser.is_open:
                self.ser.close()
                if DEBUG_CONFIG['enable_console_output']:
                    print("串口已关闭")
                time.sleep(0.1)
            
            if self.ser:
                self.ser.open()
                self.ser.reset_input_buffer()
                self.ser.reset_output_buffer()
                self.is_connected = True
                debug_print(f"✅ 串口已重新打开: {self.port}")
                return True
            else:
                return self._connect_serial()
                
        except Exception as e:
            debug_print(f"❌ 重置串口连接失败: {e}")
            self.is_connected = False
            return self._connect_serial()
    
    def put_raw_command(self, data: bytes, description: str, need_ack: bool = True):
        """同步发送原始bytes数据并等待响应"""
        if not self.check_connection():
            debug_print(f"❌ 无法发送指令: {description} - 串口未连接")
            self.reset_connection()
            return False
        
        debug_print(f"发送指令: {description}")
        
        if not self._send_raw_data(data):
            debug_print(f"❌ 发送失败，重置串口: {description}")
            self.reset_connection()
            
            if not self._send_raw_data(data):
                debug_print(f"❌ 重置后仍发送失败: {description}")
                return False
                
        self.sent_commands += 1
        
        if need_ack:
            self.waiting_for_ack = True
            response = self._wait_for_ack(description)
            if response:
                debug_print(f"✅ 收到确认: {response}")
                self.confirmed_commands += 1
                self.waiting_for_ack = False
                return True
            else:
                debug_print(f"❌ 握手失败: {description}")
                self.failed_commands += 1
                self.waiting_for_ack = False
                return False
        return True
    
    def _wait_for_ack(self, description):
        """同步等待OK响应"""
        retry_count = 0
        while retry_count < self.max_retries:
            start_time = time.time()
            while time.time() - start_time < self.handshake_timeout:
                response = self._read_immediate_response()
                if response:
                    # finish信号处理(已禁用)
                    # if "finish" in response.lower():
                    #     self.finish_signal_received = True
                    #     self.last_finish_signal = response
                    #     debug_print(f"🔔 收到finish完成信号: {response}")
                    if "ok" in response.lower():
                        return response
                time.sleep(0.01)
                
            retry_count += 1
            debug_print(f"⏰ 握手超时，重置串口，第 {retry_count}/{self.max_retries} 次尝试")
            self.reset_connection()
            time.sleep(0.1)
                
            if self.last_sent_data:
                self._send_raw_data(self.last_sent_data)
        return None
    
    def _send_raw_data(self, data):
        """发送原始数据"""
        if not self.is_connected:
            return False
            
        try:
            self.ser.write(data)
            self.ser.flush()
            self.last_sent_data = data
            return True
        except Exception as e:
            if DEBUG_CONFIG['enable_console_output']:
                print(f"发送数据错误: {e}")
            self.is_connected = False
            return False
    
    def _read_immediate_response(self):
        """立即读取响应"""
        if not self.is_connected:
            return None
            
        try:
            if self.ser.in_waiting > 0:
                data = self.ser.read(self.ser.in_waiting)
                return data.decode('utf-8', errors='ignore').strip()
            return None
        except Exception as e:
            if DEBUG_CONFIG['enable_console_output']:
                print(f"读取串口数据错误: {e}")
            self.is_connected = False
            return None
    
    # finish信号相关方法(已禁用)
    # def check_finish_signal(self):
    #     """检查是否收到finish完成信号"""
    #     if self.finish_signal_received:
    #         self.finish_signal_received = False
    #         return self.last_finish_signal
    #     return None
    
    def get_communication_stats(self):
        """获取通信统计信息"""
        return {
            'sent_commands': self.sent_commands,
            'confirmed_commands': self.confirmed_commands,
            'failed_commands': self.failed_commands,
            'success_rate': f"{(self.confirmed_commands/max(self.sent_commands,1)*100):.1f}%" if self.sent_commands > 0 else "0%"
        }
    
    def reset_buffers(self):
        """重置缓冲区"""
        if self.is_connected and self.ser and self.ser.is_open:
            try:
                self.ser.reset_input_buffer()
                self.ser.reset_output_buffer()
                if DEBUG_CONFIG['enable_console_output']:
                    print("串口缓冲区已重置")
                return True
            except Exception as e:
                if DEBUG_CONFIG['enable_console_output']:
                    print(f"重置缓冲区失败: {e}")
                self.is_connected = False
                return False
        return False
    
    def close(self):
        """关闭串口连接"""
        if self.ser and self.ser.is_open:
            self.ser.close()
            if DEBUG_CONFIG['enable_console_output']:
                print("串口已关闭")
        self.is_connected = False

class CommunicationManager:
    """简化的通信管理器 - 只保留核心功能"""
    
    def __init__(self, port=None, baudrate=None):
        # 使用配置文件中的参数，允许外部覆盖
        self.port = port or UART_CONFIG['port']
        self.baudrate = baudrate or UART_CONFIG['baudrate']
        
        # 初始化UART发送器
        self.uart_sender = UartSender(self.port, self.baudrate)
        
        # 通信状态
        self.is_connected = False
        self.last_connection_check = 0
        
        # 模式状态
        self.current_mode = None  # 'stand' 或 'go'
        self.mode_change_callback = None
        
        # 启动接收线程监听模式切换指令
        self.listening = True
        self.receive_thread = threading.Thread(target=self._listen_for_commands, daemon=True)
        self.receive_thread.start()
        
        print(f"简化通信管理器初始化完成: {self.port} @ {self.baudrate}")

    def set_mode_callback(self, callback):
        """设置模式变化回调函数"""
        self.mode_change_callback = callback

    def check_connection(self, force_check=False):
        """检查串口连接状态"""
        current_time = time.time()
        check_interval = 2.0
        
        if force_check or (current_time - self.last_connection_check > check_interval):
            self.last_connection_check = current_time
            
            # 直接使用底层UartSender的连接检查
            connected = self.uart_sender.check_connection(force_check)
            self.is_connected = connected
            return connected
        
        return self.uart_sender.is_connected

    def reset_connection(self):
        """重置串口连接"""
        result = self.uart_sender.reset_connection()
        self.is_connected = result
        return result

    def format_offset_to_hex_cmd(self, offset_x, offset_y):
        """将偏移量格式化为6个十六进制字节数组"""
        offset_x = max(-99, min(99, int(offset_x)))
        offset_y = max(-99, min(99, int(offset_y)))
        
        x_prefix = '2' if offset_x >= 0 else '1'
        y_prefix = '2' if offset_y >= 0 else '1'
        
        abs_x = abs(offset_x)
        abs_y = abs(offset_y)
        cmd_str = f"{x_prefix}{abs_x:02d}{y_prefix}{abs_y:02d}"
        
        cmd_bytes = bytes([int(d) for d in cmd_str])
        
        debug_print(f"偏移量 ({offset_x}, {offset_y}) -> 命令: {cmd_str}")
        debug_print(f"十六进制: {' '.join([f'{b:02X}' for b in cmd_bytes])}")
        
        return cmd_bytes

    def send_command(self, data, description, need_ack=True, timeout=None, wait_response=True, max_retry=None):
        """发送命令到下位机"""
        max_retry = max_retry or UART_CONFIG['max_retry']
        timeout = timeout or UART_CONFIG['ack_timeout']
        
        for attempt in range(1, max_retry + 1):
            # 检查连接状态
            if not self.check_connection(force_check=(attempt > 1)):
                debug_print(f"❌ 串口未连接，尝试重连... (第{attempt}次尝试)")
                if not self.reset_connection():
                    debug_print(f"❌ 串口重连失败 (第{attempt}次尝试)")
                    time.sleep(0.2)
                    continue
            
            # 格式化数据
            if isinstance(data, int):
                cmd_str = f"{data:06d}"
                data_bytes = bytes([int(d) for d in cmd_str])
            elif isinstance(data, (bytes, bytearray)):
                data_bytes = data
            elif isinstance(data, str):
                data_bytes = data.encode("utf-8")
            else:
                raise ValueError("不支持的数据类型")
            
            debug_print(f"发送指令: {description} (第{attempt}/{max_retry}次尝试)")
            debug_print(f"十六进制数据: {' '.join([f'{b:02X}' for b in data_bytes])}")
            
            try:
                # 发送命令
                result = self.uart_sender.put_raw_command(data_bytes, description, need_ack)
                
                if not wait_response or not need_ack:
                    return result
                
                # 等待ACK响应
                start = time.time()
                while self.uart_sender.waiting_for_ack:
                    if time.time() - start > timeout:
                        if DEBUG_CONFIG['enable_console_output']:
                            print(f"⏰ 等待ACK超时({timeout}s)，重启串口并重发...")
                        self.reset_connection()
                        time.sleep(0.2)
                        break
                    time.sleep(0.05)
                else:
                    if DEBUG_CONFIG['enable_console_output']:
                        print(f"✅ 命令发送成功，收到确认 (第{attempt}次尝试)")
                    return True
                    
            except Exception as e:
                if DEBUG_CONFIG['enable_console_output']:
                    print(f"❌ 发送指令异常: {e} (第{attempt}次尝试)")
                self.reset_connection()
                time.sleep(0.2)
        
        if DEBUG_CONFIG['enable_console_output']:
            print(f"❌ 多次重发({max_retry}次)失败: {description}")
        return False

    def send_offset_command(self, offset_x, offset_y):
        """发送偏移量命令"""
        offset_cmd = self.format_offset_to_hex_cmd(offset_x, offset_y)
        desc = f"偏移量({offset_x}, {offset_y})"
        
        return self.send_command(
            data=offset_cmd,
            description=desc,
            wait_response=True
        )

    def send_rotation_value(self, value, angle_type='large'):
        """
        发送旋转数值命令
        angle_type: 'large' (15度) 或 'small' (5度)
        value: 正数右转，负数左转
        """
        if angle_type == 'large':
            # 15度调整：正数开头1，负数开头2
            if value >= 0:
                cmd_code = 200000 + abs(value) * 1000  # 1开头
                desc = f"右转15度(值:{abs(value)})"
            else:
                cmd_code = 100000 + abs(value) * 1000  # 2开头
                desc = f"左转15度(值:{abs(value)})"
        else:  # small (5度)
            # 5度调整：正数开头3，负数开头4
            if value >= 0:
                cmd_code = 200000 + abs(value) * 1000  # 3开头
                desc = f"右转5度(值:{abs(value)})"
            else:
                cmd_code = 100000 + abs(value) * 1000  # 4开头
                desc = f"左转5度(值:{abs(value)})"
        
        return self.send_command(
            data=cmd_code,
            description=desc,
            wait_response=True
        )

    def send_system_command(self, command_name):
        """发送系统命令"""
        if command_name not in COMMAND_CODES:
            debug_print(f"未知命令: {command_name}")
            return False
        
        command_code = COMMAND_CODES[command_name]
        return self.send_command(
            data=command_code,
            description=command_name,
            wait_response=True
        )

    def _listen_for_commands(self):
        """监听下位机命令（简化版）"""
        while self.listening:
            try:
                if self.uart_sender.is_connected and self.uart_sender.ser:
                    response = self.uart_sender._read_immediate_response()
                    if response:
                        # 检查模式切换命令
                        if 'stand' in response.lower():
                            self.current_mode = 'stand'
                            if self.mode_change_callback:
                                self.mode_change_callback('stand')
                            debug_print("📢 收到待机模式指令")
                        elif 'go' in response.lower():
                            self.current_mode = 'go'
                            if self.mode_change_callback:
                                self.mode_change_callback('go')
                            debug_print("📢 收到工作模式指令")
                time.sleep(0.1)
            except Exception as e:
                debug_print(f"监听命令时出错: {e}")
                time.sleep(0.5)


    def close(self):
        """关闭通信"""
        self.listening = False
        if hasattr(self, 'receive_thread'):
            self.receive_thread.join(timeout=1)
        self.uart_sender.close()
        debug_print("通信管理器已关闭")

    def get_communication_stats(self):
        """获取通信统计信息"""
        return self.uart_sender.get_communication_stats()

    def test_connection(self):
        """测试连接"""
        try:
            if not self.check_connection(force_check=True):
                debug_print("❌ 串口连接测试失败: 无法连接到串口")
                return False
            
            debug_print(f"测试串口连接: {self.port}")
            debug_print(f"串口参数: {self.baudrate} baud")
            debug_print(f"串口状态: {'打开' if self.is_connected else '关闭'}")
            
            stats = self.get_communication_stats()
            debug_print(f"通信统计: 发送{stats['sent_commands']}个命令，确认{stats['confirmed_commands']}个，失败{stats['failed_commands']}个")
            
            self.uart_sender.reset_buffers()
            debug_print("串口连接测试完成")
            return True
                
        except Exception as e:
            debug_print(f"串口测试错误: {e}")
            return False
