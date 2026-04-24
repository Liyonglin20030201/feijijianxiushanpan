#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
飞机检修沙盘游戏
基于tkinter的交互式飞机检修模拟游戏
"""

import tkinter as tk
from tkinter import ttk, messagebox
import xml.etree.ElementTree as ET
import random
import time
import csv
import os
from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any


class ToolSystem:
    """工具系统类：管理工具箱和工具选择"""
    
    def __init__(self, config_path: str):
        self.tools: Dict[str, Dict[str, Any]] = {}
        self.selected_tool: Optional[str] = None
        self._load_tools(config_path)
    
    def _load_tools(self, config_path: str):
        """从XML文件加载工具配置"""
        try:
            tree = ET.parse(config_path)
            root = tree.getroot()
            
            for tool_elem in root.findall('tool'):
                tool_id = tool_elem.get('id')
                self.tools[tool_id] = {
                    'id': tool_id,
                    'name': tool_elem.get('name', ''),
                    'icon': tool_elem.get('icon', '🔧'),
                    'description': tool_elem.get('description', ''),
                    'efficiency_bonus': float(tool_elem.findtext('efficiency_bonus', '1.0')),
                    'time_penalty': int(tool_elem.findtext('time_penalty', '0'))
                }
        except Exception as e:
            print(f"加载工具配置失败: {e}")
    
    def select_tool(self, tool_id: str) -> bool:
        """选择指定工具"""
        if tool_id in self.tools:
            self.selected_tool = tool_id
            return True
        return False
    
    def get_selected_tool(self) -> Optional[Dict[str, Any]]:
        """获取当前选中的工具"""
        if self.selected_tool:
            return self.tools.get(self.selected_tool)
        return None
    
    def get_all_tools(self) -> List[Dict[str, Any]]:
        """获取所有工具列表"""
        return list(self.tools.values())
    
    def calculate_time_cost(self, base_time: int, required_tool: str) -> Tuple[int, bool]:
        """
        计算实际耗时和工具匹配状态
        返回: (实际耗时, 工具是否匹配)
        """
        selected = self.get_selected_tool()
        
        if not selected:
            return base_time + 10, False
        
        if selected['id'] == required_tool:
            actual_time = int(base_time * selected['efficiency_bonus'])
            return actual_time, True
        else:
            actual_time = base_time + selected['time_penalty']
            return actual_time, False


class Part:
    """零件类：表示飞机上的一个零件"""
    
    BASE_CANVAS_WIDTH = 800
    BASE_CANVAS_HEIGHT = 600
    
    def __init__(self, part_id: str, name: str, description: str,
                 x: int, y: int, width: int, height: int,
                 wear_threshold: int, dependencies: List[str]):
        self.id = part_id
        self.name = name
        self.description = description
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.rel_x = x / self.BASE_CANVAS_WIDTH
        self.rel_y = y / self.BASE_CANVAS_HEIGHT
        self.rel_width = width / self.BASE_CANVAS_WIDTH
        self.rel_height = height / self.BASE_CANVAS_HEIGHT
        self.wear_threshold = wear_threshold
        self.dependencies = dependencies
        self.wear_level = random.randint(0, 90)
        self.is_disassembled = False
        self.fault: Optional[Dict[str, Any]] = None
        self.current_step_index = 0
        self.completed_steps: List[int] = []
    
    def get_scaled_bounds(self, canvas_width: int, canvas_height: int) -> Tuple[int, int, int, int]:
        """根据Canvas实际尺寸计算缩放后的坐标边界"""
        scale_x = canvas_width / self.BASE_CANVAS_WIDTH
        scale_y = canvas_height / self.BASE_CANVAS_HEIGHT
        scale = min(scale_x, scale_y)
        
        offset_x = (canvas_width - self.BASE_CANVAS_WIDTH * scale) / 2
        offset_y = (canvas_height - self.BASE_CANVAS_HEIGHT * scale) / 2
        
        x1 = int(offset_x + self.x * scale)
        y1 = int(offset_y + self.y * scale)
        x2 = int(offset_x + (self.x + self.width) * scale)
        y2 = int(offset_y + (self.y + self.height) * scale)
        
        return x1, y1, x2, y2


class PartManager:
    """零件管理器：管理所有零件及其状态"""
    
    def __init__(self, config_path: str):
        self.parts: Dict[str, Part] = {}
        self._load_parts(config_path)
    
    def _load_parts(self, config_path: str):
        """从XML文件加载零件配置"""
        try:
            tree = ET.parse(config_path)
            root = tree.getroot()
            
            for part_elem in root.findall('part'):
                part_id = part_elem.get('id')
                dependencies = []
                deps_elem = part_elem.find('dependencies')
                if deps_elem is not None:
                    for dep in deps_elem.findall('dependency'):
                        dependencies.append(dep.text)
                
                part = Part(
                    part_id=part_id,
                    name=part_elem.get('name', ''),
                    description=part_elem.get('description', ''),
                    x=int(part_elem.get('x', 0)),
                    y=int(part_elem.get('y', 0)),
                    width=int(part_elem.get('width', 0)),
                    height=int(part_elem.get('height', 0)),
                    wear_threshold=int(part_elem.findtext('wear_threshold', '70')),
                    dependencies=dependencies
                )
                self.parts[part_id] = part
        except Exception as e:
            print(f"加载零件配置失败: {e}")
    
    def get_part(self, part_id: str) -> Optional[Part]:
        """获取指定零件"""
        return self.parts.get(part_id)
    
    def get_all_parts(self) -> List[Part]:
        """获取所有零件"""
        return list(self.parts.values())
    
    def can_disassemble(self, part_id: str) -> Tuple[bool, str]:
        """
        检查是否可以拆卸指定零件
        返回: (是否可以拆卸, 原因描述)
        """
        part = self.get_part(part_id)
        if not part:
            return False, "零件不存在"
        
        if part.is_disassembled:
            return False, "零件已经拆卸"
        
        for dep_id in part.dependencies:
            dep_part = self.get_part(dep_id)
            if dep_part:
                if not dep_part.is_disassembled:
                    return False, f"需要先拆卸依赖零件: {dep_part.name}"
                
                if dep_part.fault and dep_part.current_step_index < len(dep_part.fault['steps']):
                    return False, f"依赖零件 {dep_part.name} 的故障尚未完成修复"
        
        return True, ""
    
    def randomize_wear(self):
        """随机化所有零件的磨损程度"""
        for part in self.parts.values():
            part.wear_level = random.randint(0, 95)
            part.is_disassembled = False
            part.fault = None
            part.current_step_index = 0
            part.completed_steps = []


class Fault:
    """故障类：表示一个故障及其检修步骤"""
    
    def __init__(self, fault_id: str, name: str, description: str,
                 steps: List[Dict[str, Any]], score_value: int):
        self.id = fault_id
        self.name = name
        self.description = description
        self.steps = steps
        self.score_value = score_value


class FaultManager:
    """故障管理器：管理故障类型和故障生成"""
    
    def __init__(self, config_path: str):
        self.fault_types: Dict[str, Fault] = {}
        self._load_faults(config_path)
    
    def _load_faults(self, config_path: str):
        """从XML文件加载故障配置"""
        try:
            tree = ET.parse(config_path)
            root = tree.getroot()
            
            for fault_elem in root.findall('fault'):
                fault_id = fault_elem.get('id')
                steps = []
                
                steps_elem = fault_elem.find('steps')
                if steps_elem is not None:
                    for step_elem in steps_elem.findall('step'):
                        steps.append({
                            'id': int(step_elem.get('id', 0)),
                            'name': step_elem.get('name', ''),
                            'action': step_elem.get('action', ''),
                            'tool': step_elem.get('tool', ''),
                            'time_cost': int(step_elem.get('time_cost', 10))
                        })
                
                fault = Fault(
                    fault_id=fault_id,
                    name=fault_elem.get('name', ''),
                    description=fault_elem.get('description', ''),
                    steps=steps,
                    score_value=int(fault_elem.findtext('score_value', '100'))
                )
                self.fault_types[fault_id] = fault
        except Exception as e:
            print(f"加载故障配置失败: {e}")
    
    def get_fault_type(self, fault_id: str) -> Optional[Fault]:
        """获取指定故障类型"""
        return self.fault_types.get(fault_id)
    
    def get_all_fault_types(self) -> List[Fault]:
        """获取所有故障类型"""
        return list(self.fault_types.values())
    
    def generate_random_faults(self, part_manager: PartManager, 
                                min_faults: int = 1, max_faults: int = 3) -> List[Tuple[str, str]]:
        """
        根据零件磨损程度随机生成故障
        返回: [(零件ID, 故障ID), ...]
        """
        generated_faults = []
        fault_types = self.get_all_fault_types()
        
        if not fault_types:
            return generated_faults
        
        parts_over_threshold = []
        for part in part_manager.get_all_parts():
            if part.wear_level >= part.wear_threshold:
                parts_over_threshold.append(part)
        
        num_faults = min(random.randint(min_faults, max_faults), 
                         len(parts_over_threshold))
        
        if parts_over_threshold:
            selected_parts = random.sample(parts_over_threshold, 
                                          min(num_faults, len(parts_over_threshold)))
            
            for part in selected_parts:
                selected_fault = random.choice(fault_types)
                part.fault = {
                    'id': selected_fault.id,
                    'name': selected_fault.name,
                    'description': selected_fault.description,
                    'steps': selected_fault.steps.copy(),
                    'score_value': selected_fault.score_value
                }
                generated_faults.append((part.id, selected_fault.id))
        
        return generated_faults


class Timer:
    """计时器类：管理游戏倒计时"""
    
    def __init__(self, total_seconds: int = 300):
        self.total_seconds = int(total_seconds)
        self.remaining_seconds = int(total_seconds)
        self.is_running = False
        self.start_time: Optional[float] = None
        self.paused_time: float = 0.0
    
    def start(self):
        """开始计时"""
        if not self.is_running:
            self.is_running = True
            self.start_time = time.time()
    
    def pause(self):
        """暂停计时"""
        if self.is_running and self.start_time:
            self.paused_time = time.time() - self.start_time
            self.is_running = False
    
    def resume(self):
        """继续计时"""
        if not self.is_running:
            self.is_running = True
            self.start_time = time.time() - self.paused_time
            self.paused_time = 0.0
    
    def get_remaining(self) -> int:
        """获取剩余秒数"""
        if self.is_running and self.start_time:
            elapsed = int(time.time() - self.start_time)
            self.remaining_seconds = max(0, self.total_seconds - elapsed)
        
        return int(self.remaining_seconds)
    
    def add_time(self, seconds: int):
        """增加或减少时间（负数为减少），确保所有操作使用整数"""
        seconds = int(seconds)
        self.total_seconds = max(0, int(self.total_seconds + seconds))
        
        if self.is_running and self.start_time:
            elapsed = int(time.time() - self.start_time)
            self.remaining_seconds = max(0, int(self.total_seconds - elapsed))
        else:
            self.remaining_seconds = int(self.total_seconds)
    
    def is_time_up(self) -> bool:
        """检查时间是否到了"""
        return self.get_remaining() <= 0
    
    def reset(self, total_seconds: int = None):
        """重置计时器"""
        if total_seconds:
            self.total_seconds = int(total_seconds)
        self.remaining_seconds = int(self.total_seconds)
        self.is_running = False
        self.start_time = None
        self.paused_time = 0.0


class ScoringEngine:
    """评分引擎：计算玩家得分和评级"""
    
    def __init__(self):
        self.score = 0
        self.base_score = 0
        self.penalties = 0
        self.bonuses = 0
        self.step_accuracy = 1.0
        self.time_bonus = 0
        self.tool_accuracy = 1.0
        
        self.rating_thresholds = {
            'S': 0.90,
            'A': 0.75,
            'B': 0.60,
            'C': 0.40,
            'D': 0.0
        }
        
        self.rating_messages = {
            'S': "完美！您是顶级检修工程师！",
            'A': "优秀！您的检修技术非常出色！",
            'B': "良好！继续努力可以做得更好！",
            'C': "合格！基本掌握了检修流程！",
            'D': "不合格！需要加强训练！"
        }
    
    def add_score(self, points: int):
        """增加得分"""
        self.score += points
        self.base_score += points
    
    def add_penalty(self, points: int):
        """增加扣分"""
        self.penalties += points
        self.score = max(0, self.score - points)
    
    def add_time_bonus(self, remaining_percent: float):
        """根据剩余时间计算时间加成"""
        self.time_bonus = int(remaining_percent * 50)
        self.score += self.time_bonus
    
    def calculate_rating(self, total_possible_score: int) -> Tuple[str, str, float]:
        """
        计算评级
        返回: (评级, 评语, 得分百分比)
        """
        if total_possible_score <= 0:
            return 'D', self.rating_messages['D'], 0.0
        
        score_percent = self.score / total_possible_score
        
        for rating in ['S', 'A', 'B', 'C']:
            if score_percent >= self.rating_thresholds[rating]:
                return rating, self.rating_messages[rating], score_percent
        
        return 'D', self.rating_messages['D'], score_percent
    
    def reset(self):
        """重置评分"""
        self.score = 0
        self.base_score = 0
        self.penalties = 0
        self.bonuses = 0
        self.time_bonus = 0


class MaintenanceLog:
    """检修日志类：记录每局游戏的检修日志"""
    
    def __init__(self, log_dir: str = "logs"):
        self.log_dir = log_dir
        self.entries: List[Dict[str, Any]] = []
        self.game_start_time: Optional[datetime] = None
        
        if not os.path.exists(log_dir):
            os.makedirs(log_dir)
    
    def start_game(self):
        """开始记录游戏"""
        self.game_start_time = datetime.now()
        self.entries = []
    
    def log_action(self, part_id: str, part_name: str, action: str, 
                   tool_used: Optional[str], tool_correct: bool,
                   time_spent: int, step_name: str = ""):
        """记录一个检修动作"""
        entry = {
            'timestamp': datetime.now().isoformat(),
            'part_id': part_id,
            'part_name': part_name,
            'action': action,
            'step_name': step_name,
            'tool_used': tool_used or 'None',
            'tool_correct': tool_correct,
            'time_spent': time_spent
        }
        self.entries.append(entry)
    
    def save_log(self, final_score: int, rating: str, 
                 faults_resolved: int, total_faults: int) -> str:
        """保存日志到CSV文件"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"maintenance_log_{timestamp}.csv"
        filepath = os.path.join(self.log_dir, filename)
        
        with open(filepath, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            
            writer.writerow(['=== 飞机检修游戏报告 ==='])
            writer.writerow(['游戏开始时间', self.game_start_time.strftime("%Y-%m-%d %H:%M:%S") if self.game_start_time else 'N/A'])
            writer.writerow(['游戏结束时间', datetime.now().strftime("%Y-%m-%d %H:%M:%S")])
            writer.writerow(['最终得分', final_score])
            writer.writerow(['评级', rating])
            writer.writerow(['故障解决数', f"{faults_resolved}/{total_faults}"])
            writer.writerow([])
            
            writer.writerow(['=== 详细检修日志 ==='])
            writer.writerow(['时间戳', '零件ID', '零件名称', '动作', '步骤', '使用工具', '工具正确', '耗时(秒)'])
            
            for entry in self.entries:
                writer.writerow([
                    entry['timestamp'],
                    entry['part_id'],
                    entry['part_name'],
                    entry['action'],
                    entry['step_name'],
                    entry['tool_used'],
                    '是' if entry['tool_correct'] else '否',
                    entry['time_spent']
                ])
        
        return filepath


class PartDetailWindow:
    """零件详情窗口：显示零件状态和检修步骤"""
    
    def __init__(self, parent, part: Part, game_engine):
        self.window = tk.Toplevel(parent)
        self.window.title(f"零件详情 - {part.name}")
        self.window.geometry("450x400")
        self.window.resizable(False, False)
        self.window.transient(parent)
        self.window.grab_set()
        
        self.part = part
        self.game_engine = game_engine
        
        self._create_widgets()
    
    def _create_widgets(self):
        """创建窗口组件"""
        main_frame = ttk.Frame(self.window, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        info_frame = ttk.LabelFrame(main_frame, text="零件信息", padding="5")
        info_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(info_frame, text=f"名称: {self.part.name}").pack(anchor=tk.W)
        ttk.Label(info_frame, text=f"描述: {self.part.description}").pack(anchor=tk.W)
        
        wear_frame = ttk.Frame(info_frame)
        wear_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(wear_frame, text="磨损度: ").pack(side=tk.LEFT)
        wear_bar = ttk.Progressbar(wear_frame, length=200, mode='determinate')
        wear_bar.pack(side=tk.LEFT, padx=5)
        wear_bar['value'] = self.part.wear_level
        
        wear_color = 'red' if self.part.wear_level >= self.part.wear_threshold else 'green'
        ttk.Label(wear_frame, text=f"{self.part.wear_level}%", 
                 foreground=wear_color).pack(side=tk.LEFT)
        
        status_frame = ttk.Frame(info_frame)
        status_frame.pack(fill=tk.X, pady=2)
        status_text = "已拆卸" if self.part.is_disassembled else "已安装"
        status_color = "orange" if self.part.is_disassembled else "green"
        ttk.Label(status_frame, text=f"状态: {status_text}", 
                 foreground=status_color).pack(anchor=tk.W)
        
        if self.part.fault:
            fault_frame = ttk.LabelFrame(main_frame, text="故障信息", padding="5")
            fault_frame.pack(fill=tk.X, pady=5)
            
            ttk.Label(fault_frame, text=f"故障: {self.part.fault['name']}",
                     foreground='red').pack(anchor=tk.W)
            ttk.Label(fault_frame, text=f"描述: {self.part.fault['description']}").pack(anchor=tk.W)
            
            steps_frame = ttk.LabelFrame(main_frame, text="检修步骤", padding="5")
            steps_frame.pack(fill=tk.BOTH, expand=True, pady=5)
            
            canvas = tk.Canvas(steps_frame)
            scrollbar = ttk.Scrollbar(steps_frame, orient="vertical", command=canvas.yview)
            scrollable_frame = ttk.Frame(canvas)
            
            scrollable_frame.bind(
                "<Configure>",
                lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
            )
            
            canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
            canvas.configure(yscrollcommand=scrollbar.set)
            
            steps = self.part.fault['steps']
            current_step = self.part.current_step_index
            
            for i, step in enumerate(steps):
                step_frame = ttk.Frame(scrollable_frame)
                step_frame.pack(fill=tk.X, pady=2)
                
                is_completed = i < current_step
                is_current = i == current_step
                
                if is_completed:
                    status_icon = "✓"
                    status_color = "green"
                elif is_current:
                    status_icon = "→"
                    status_color = "blue"
                else:
                    status_icon = "○"
                    status_color = "gray"
                
                ttk.Label(step_frame, text=status_icon, foreground=status_color,
                         font=('Arial', 10, 'bold')).pack(side=tk.LEFT)
                
                tool_info = f" [工具: {self.game_engine.tool_system.tools.get(step['tool'], {}).get('name', step['tool'])}]"
                step_text = f"步骤{i+1}: {step['name']}{tool_info}"
                ttk.Label(step_frame, text=step_text).pack(side=tk.LEFT, padx=5)
            
            canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X, pady=10)
        
        if self.part.fault:
            if self.part.current_step_index < len(self.part.fault['steps']):
                current_step = self.part.fault['steps'][self.part.current_step_index]
                tool_name = self.game_engine.tool_system.tools.get(
                    current_step['tool'], {}
                ).get('name', current_step['tool'])
                
                btn_text = f"执行: {current_step['name']}"
                action_btn = ttk.Button(button_frame, text=btn_text,
                                       command=self._execute_step)
                action_btn.pack(side=tk.LEFT, padx=5)
                
                hint_text = f"需要工具: {tool_name}"
                selected_tool = self.game_engine.tool_system.get_selected_tool()
                if selected_tool:
                    hint_text += f" (当前选择: {selected_tool['name']})"
                ttk.Label(button_frame, text=hint_text).pack(side=tk.LEFT, padx=10)
        
        ttk.Button(button_frame, text="关闭", 
                  command=self.window.destroy).pack(side=tk.RIGHT, padx=5)
    
    def _execute_step(self):
        """执行当前检修步骤"""
        if not self.part.fault:
            return
        
        current_step_idx = self.part.current_step_index
        if current_step_idx >= len(self.part.fault['steps']):
            return
        
        step = self.part.fault['steps'][current_step_idx]
        required_tool = step['tool']
        base_time = step['time_cost']
        
        actual_time, tool_correct = self.game_engine.tool_system.calculate_time_cost(
            base_time, required_tool
        )
        
        selected_tool = self.game_engine.tool_system.get_selected_tool()
        tool_id = selected_tool['id'] if selected_tool else None
        
        if step['action'] == 'disassemble':
            can_do, reason = self.game_engine.part_manager.can_disassemble(self.part.id)
            if not can_do:
                messagebox.showwarning("操作失败", 
                    f"无法拆卸 {self.part.name}！\n{reason}")
                return
            self.part.is_disassembled = True
        
        elif step['action'] == 'assemble':
            self.part.is_disassembled = False
        
        if not tool_correct:
            self.game_engine.scoring_engine.add_penalty(10)
            messagebox.showwarning("工具不匹配", 
                f"步骤 '{step['name']}' 需要使用正确的工具！\n已扣除10分并增加 {actual_time - base_time} 秒时间惩罚。")
        
        self.game_engine.timer.add_time(-actual_time)
        
        self.game_engine.maintenance_log.log_action(
            part_id=self.part.id,
            part_name=self.part.name,
            action=step['action'],
            tool_used=tool_id,
            tool_correct=tool_correct,
            time_spent=actual_time,
            step_name=step['name']
        )
        
        self.part.current_step_index += 1
        
        if self.part.current_step_index >= len(self.part.fault['steps']):
            score_value = self.part.fault['score_value']
            self.game_engine.scoring_engine.add_score(score_value)
            self.game_engine.resolved_faults += 1
            messagebox.showinfo("故障修复完成", 
                f"恭喜！{self.part.name} 的故障已修复！\n获得 {score_value} 分！")
        
        self.game_engine.update_ui()
        self.window.destroy()


class GameEngine:
    """游戏引擎：统筹管理整个游戏"""
    
    def __init__(self, config_dir: str = "config"):
        self.config_dir = config_dir
        
        self.tool_system = ToolSystem(os.path.join(config_dir, "tools.xml"))
        self.part_manager = PartManager(os.path.join(config_dir, "parts.xml"))
        self.fault_manager = FaultManager(os.path.join(config_dir, "faults.xml"))
        self.timer = Timer(total_seconds=300)
        self.scoring_engine = ScoringEngine()
        self.maintenance_log = MaintenanceLog()
        
        self.is_game_running = False
        self.total_faults = 0
        self.resolved_faults = 0
        
        self._calculate_total_possible_score()
    
    def _calculate_total_possible_score(self):
        """计算可能的最高得分"""
        self.max_possible_score = sum(
            f.score_value for f in self.fault_manager.get_all_fault_types()
        ) + 50
    
    def start_new_game(self):
        """开始新游戏"""
        self.part_manager.randomize_wear()
        self.tool_system.selected_tool = None
        self.timer.reset(total_seconds=300)
        self.scoring_engine.reset()
        self.maintenance_log.start_game()
        self.resolved_faults = 0
        
        generated_faults = self.fault_manager.generate_random_faults(
            self.part_manager, min_faults=1, max_faults=3
        )
        self.total_faults = len(generated_faults)
        
        self.is_game_running = True
        self.timer.start()
        
        return generated_faults
    
    def pause_game(self):
        """暂停游戏"""
        if self.is_game_running:
            self.timer.pause()
    
    def resume_game(self):
        """继续游戏"""
        if self.is_game_running:
            self.timer.resume()
    
    def is_game_over(self) -> bool:
        """检查游戏是否结束"""
        return self.timer.is_time_up() or self.resolved_faults >= self.total_faults
    
    def end_game(self) -> Tuple[int, str, float]:
        """结束游戏并计算最终得分"""
        self.timer.pause()
        self.is_game_running = False
        
        remaining_percent = self.timer.get_remaining() / self.timer.total_seconds
        self.scoring_engine.add_time_bonus(remaining_percent)
        
        rating, message, percent = self.scoring_engine.calculate_rating(
            self.max_possible_score
        )
        
        log_path = self.maintenance_log.save_log(
            final_score=self.scoring_engine.score,
            rating=rating,
            faults_resolved=self.resolved_faults,
            total_faults=self.total_faults
        )
        
        return self.scoring_engine.score, rating, percent
    
    def update_ui(self):
        """更新UI的占位方法，实际由主窗口调用"""
        pass


class AircraftMaintenanceGame:
    """飞机检修游戏主窗口"""
    
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("飞机检修沙盘游戏")
        self.root.geometry("1200x700")
        self.root.resizable(True, True)
        
        self.game_engine = GameEngine()
        self.game_engine.update_ui = self._update_ui
        
        self.part_hotspots: Dict[str, int] = {}
        self.blink_state = False
        
        self._create_menu()
        self._create_main_layout()
        self._update_toolbox()
        
        self._show_start_screen()
    
    def _create_menu(self):
        """创建菜单"""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        game_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="游戏", menu=game_menu)
        game_menu.add_command(label="新游戏", command=self._start_new_game)
        game_menu.add_separator()
        game_menu.add_command(label="退出", command=self.root.quit)
        
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="帮助", menu=help_menu)
        help_menu.add_command(label="游戏说明", command=self._show_help)
        help_menu.add_command(label="关于", command=self._show_about)
    
    def _create_main_layout(self):
        """创建主布局"""
        self.main_paned = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        self.main_paned.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        left_frame = ttk.Frame(self.main_paned)
        self.main_paned.add(left_frame, weight=3)
        
        self.aircraft_canvas = tk.Canvas(left_frame, bg="lightgray", 
                                         relief=tk.SUNKEN, bd=2)
        self.aircraft_canvas.pack(fill=tk.BOTH, expand=True)
        
        self.aircraft_canvas.bind('<Configure>', self._on_canvas_resize)
        
        right_frame = ttk.Frame(self.main_paned)
        self.main_paned.add(right_frame, weight=1)
        
        self.toolbox_frame = ttk.LabelFrame(right_frame, text="工具箱", padding="5")
        self.toolbox_frame.pack(fill=tk.X, pady=5)
        
        self.timer_frame = ttk.LabelFrame(right_frame, text="检修计时", padding="5")
        self.timer_frame.pack(fill=tk.X, pady=5)
        
        self.score_frame = ttk.LabelFrame(right_frame, text="客户验收评分", padding="5")
        self.score_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        self._create_timer_widgets()
        self._create_score_widgets()
    
    def _create_timer_widgets(self):
        """创建计时器组件"""
        self.time_progress = ttk.Progressbar(self.timer_frame, 
                                             length=200, mode='determinate')
        self.time_progress.pack(fill=tk.X, pady=5)
        
        self.time_label = ttk.Label(self.timer_frame, 
                                    text="剩余时间: 300 秒",
                                    font=('Arial', 14, 'bold'))
        self.time_label.pack(pady=5)
        
        self.status_label = ttk.Label(self.timer_frame, 
                                      text="状态: 未开始",
                                      font=('Arial', 10))
        self.status_label.pack(pady=2)
    
    def _create_score_widgets(self):
        """创建评分组件"""
        self.score_label = ttk.Label(self.score_frame, 
                                     text="当前得分: 0",
                                     font=('Arial', 12, 'bold'))
        self.score_label.pack(pady=5)
        
        self.rating_label = ttk.Label(self.score_frame, 
                                      text="评级: -",
                                      font=('Arial', 16, 'bold'))
        self.rating_label.pack(pady=5)
        
        self.faults_label = ttk.Label(self.score_frame, 
                                      text="故障进度: 0/0",
                                      font=('Arial', 10))
        self.faults_label.pack(pady=5)
        
        self.message_label = ttk.Label(self.score_frame, 
                                       text="",
                                       font=('Arial', 10),
                                       wraplength=200)
        self.message_label.pack(pady=10, fill=tk.X)
    
    def _update_toolbox(self):
        """更新工具箱显示"""
        for widget in self.toolbox_frame.winfo_children():
            widget.destroy()
        
        tools = self.game_engine.tool_system.get_all_tools()
        
        tools_frame = ttk.Frame(self.toolbox_frame)
        tools_frame.pack(fill=tk.X, pady=5)
        
        for tool in tools:
            is_selected = (tool['id'] == self.game_engine.tool_system.selected_tool)
            
            btn_text = f"{tool['icon']} {tool['name']}"
            btn = ttk.Button(tools_frame, text=btn_text,
                           command=lambda t=tool['id']: self._select_tool(t))
            
            if is_selected:
                btn.configure(style='Selected.TButton')
            
            btn.pack(fill=tk.X, pady=2)
        
        selected = self.game_engine.tool_system.get_selected_tool()
        if selected:
            info_text = f"当前: {selected['name']}\n效率加成: {(1-selected['efficiency_bonus'])*100:.0f}%"
            ttk.Label(self.toolbox_frame, text=info_text, 
                     font=('Arial', 9), foreground='blue').pack(pady=5)
    
    def _select_tool(self, tool_id: str):
        """选择工具"""
        self.game_engine.tool_system.select_tool(tool_id)
        self._update_toolbox()
    
    def _draw_aircraft_diagram(self):
        """绘制飞机剖面图，使用缩放坐标系统"""
        self.aircraft_canvas.delete("all")
        
        canvas_width = self.aircraft_canvas.winfo_width()
        canvas_height = self.aircraft_canvas.winfo_height()
        
        if canvas_width < 10 or canvas_height < 10:
            return
        
        self.aircraft_canvas.create_text(
            canvas_width // 2, 30,
            text="✈️ 飞机检修沙盘 - 点击闪烁区域进行检修",
            font=('Arial', 14, 'bold'),
            fill='navy'
        )
        
        parts = self.game_engine.part_manager.get_all_parts()
        for part in parts:
            has_fault = part.fault is not None
            is_current = (has_fault and part.current_step_index < len(part.fault['steps']))
            
            if has_fault:
                fill_color = '#ffcccc' if is_current else '#ffffcc'
                outline_color = 'red' if is_current else 'orange'
            elif part.is_disassembled:
                fill_color = '#fff0e6'
                outline_color = 'orange'
            else:
                fill_color = '#e6f2ff'
                outline_color = 'blue'
            
            x1, y1, x2, y2 = part.get_scaled_bounds(canvas_width, canvas_height)
            
            if part.fault is not None and part.current_step_index < len(part.fault['steps']):
                tag = f"part_{part.id}_blink"
                self.aircraft_canvas.create_rectangle(
                    x1 - 3, y1 - 3, x2 + 3, y2 + 3,
                    outline='red',
                    dash=(5, 5),
                    width=2,
                    tags=tag
                )
            
            hotspot = self.aircraft_canvas.create_rectangle(
                x1, y1, x2, y2,
                fill=fill_color,
                outline=outline_color,
                width=2,
                tags=f"part_{part.id}"
            )
            
            self.aircraft_canvas.tag_bind(
                f"part_{part.id}", '<Button-1>',
                lambda event, p=part: self._on_part_click(p)
            )
            self.aircraft_canvas.tag_bind(
                f"part_{part.id}", '<Enter>',
                lambda event, c=self.aircraft_canvas: c.config(cursor='hand2')
            )
            self.aircraft_canvas.tag_bind(
                f"part_{part.id}", '<Leave>',
                lambda event, c=self.aircraft_canvas: c.config(cursor='')
            )
            
            cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
            
            status_icon = ""
            if has_fault:
                if part.current_step_index >= len(part.fault['steps']):
                    status_icon = "✓"
                    status_color = 'green'
                else:
                    status_icon = "⚠"
                    status_color = 'red'
            elif part.is_disassembled:
                status_icon = "🔧"
                status_color = 'orange'
            
            if status_icon:
                self.aircraft_canvas.create_text(
                    cx, cy - 10,
                    text=status_icon,
                    font=('Arial', 16, 'bold'),
                    fill=status_color
                )
            
            self.aircraft_canvas.create_text(
                cx, cy + 10,
                text=part.name,
                font=('Arial', 9, 'bold'),
                fill='black'
            )
            
            if has_fault and part.current_step_index < len(part.fault['steps']):
                progress_text = f"{part.current_step_index}/{len(part.fault['steps'])}"
                self.aircraft_canvas.create_text(
                    cx, cy + 25,
                    text=progress_text,
                    font=('Arial', 8),
                    fill='red'
                )
    
    def _on_part_click(self, part: Part):
        """处理零件点击事件"""
        if not self.game_engine.is_game_running:
            messagebox.showinfo("提示", "请先开始新游戏！")
            return
        
        PartDetailWindow(self.root, part, self.game_engine)
    
    def _on_canvas_resize(self, event):
        """Canvas大小变化时重绘"""
        self._draw_aircraft_diagram()
    
    def _update_ui(self):
        """更新UI显示"""
        self._update_toolbox()
        self._draw_aircraft_diagram()
        
        remaining = self.game_engine.timer.get_remaining()
        total = self.game_engine.timer.total_seconds
        
        self.time_progress['value'] = (remaining / total) * 100 if total > 0 else 0
        self.time_label['text'] = f"剩余时间: {remaining} 秒"
        
        if remaining <= 30:
            self.time_label['foreground'] = 'red'
        elif remaining <= 60:
            self.time_label['foreground'] = 'orange'
        else:
            self.time_label['foreground'] = 'green'
        
        status_text = "状态: 游戏中" if self.game_engine.is_game_running else "状态: 未开始"
        self.status_label['text'] = status_text
        
        self.score_label['text'] = f"当前得分: {self.game_engine.scoring_engine.score}"
        self.faults_label['text'] = f"故障进度: {self.game_engine.resolved_faults}/{self.game_engine.total_faults}"
        
        if self.game_engine.is_game_over():
            self._show_game_over()
    
    def _show_start_screen(self):
        """显示开始界面"""
        canvas_width = 800
        canvas_height = 600
        
        self.aircraft_canvas.delete("all")
        
        self.aircraft_canvas.create_text(
            canvas_width // 2, 100,
            text="✈️ 飞机检修沙盘游戏 ✈️",
            font=('Arial', 28, 'bold'),
            fill='navy'
        )
        
        instructions = [
            "游戏说明:",
            "",
            "1. 点击「新游戏」开始检修任务",
            "2. 选择工具箱中的工具",
            "3. 点击飞机上闪烁的故障区域",
            "4. 按照正确顺序执行检修步骤",
            "5. 使用正确工具可获得时间加成",
            "6. 在时间结束前修复所有故障！",
            "",
            "祝您检修顺利！"
        ]
        
        for i, line in enumerate(instructions):
            self.aircraft_canvas.create_text(
                canvas_width // 2, 180 + i * 30,
                text=line,
                font=('Arial', 12 if i == 0 else 11),
                fill='black' if i == 0 else 'darkslategray'
            )
        
        start_btn = ttk.Button(self.aircraft_canvas, text="开始新游戏", 
                               command=self._start_new_game)
        self.aircraft_canvas.create_window(
            canvas_width // 2, 450,
            window=start_btn,
            width=150,
            height=40
        )
    
    def _start_new_game(self):
        """开始新游戏"""
        try:
            generated_faults = self.game_engine.start_new_game()
            
            fault_names = []
            for part_id, fault_id in generated_faults:
                part = self.game_engine.part_manager.get_part(part_id)
                fault = self.game_engine.fault_manager.get_fault_type(fault_id)
                if part and fault:
                    fault_names.append(f"- {part.name}: {fault.name}")
            
            fault_text = "\n".join(fault_names) if fault_names else "无故障生成"
            
            messagebox.showinfo("新游戏开始", 
                f"检修任务已生成！\n\n发现以下故障:\n{fault_text}\n\n请在 {self.game_engine.timer.total_seconds} 秒内完成所有检修！")
            
            self._draw_aircraft_diagram()
            self._start_timer_loop()
            self._start_blink_loop()
            
        except Exception as e:
            messagebox.showerror("错误", f"启动游戏失败: {e}")
    
    def _start_timer_loop(self):
        """启动计时器循环"""
        if self.game_engine.is_game_running:
            self._update_ui()
            self.root.after(1000, self._start_timer_loop)
    
    def _start_blink_loop(self):
        """启动闪烁效果循环"""
        if self.game_engine.is_game_running:
            self.blink_state = not self.blink_state
            
            parts = self.game_engine.part_manager.get_all_parts()
            for part in parts:
                tag = f"part_{part.id}_blink"
                if part.fault is not None and part.current_step_index < len(part.fault['steps']):
                    if self.blink_state:
                        self.aircraft_canvas.itemconfigure(tag, outline='red')
                    else:
                        self.aircraft_canvas.itemconfigure(tag, outline='yellow')
            
            self.root.after(500, self._start_blink_loop)
    
    def _show_game_over(self):
        """显示游戏结束界面"""
        self.game_engine.pause_game()
        
        score, rating, percent = self.game_engine.end_game()
        
        canvas_width = 800
        canvas_height = 600
        
        self.aircraft_canvas.delete("all")
        
        rating_colors = {
            'S': 'gold',
            'A': 'green',
            'B': 'blue',
            'C': 'orange',
            'D': 'red'
        }
        
        self.aircraft_canvas.create_text(
            canvas_width // 2, 100,
            text="检修任务完成！",
            font=('Arial', 24, 'bold'),
            fill='navy'
        )
        
        self.aircraft_canvas.create_text(
            canvas_width // 2, 180,
            text=f"最终评分: {rating}",
            font=('Arial', 36, 'bold'),
            fill=rating_colors.get(rating, 'black')
        )
        
        self.aircraft_canvas.create_text(
            canvas_width // 2, 230,
            text=f"得分: {score} 分 ({percent*100:.0f}%)",
            font=('Arial', 16),
            fill='darkslategray'
        )
        
        self.aircraft_canvas.create_text(
            canvas_width // 2, 280,
            text=f"故障修复: {self.game_engine.resolved_faults}/{self.game_engine.total_faults}",
            font=('Arial', 14),
            fill='darkslategray'
        )
        
        messages = {
            'S': "完美！您是顶级检修工程师！\n所有故障都被完美修复！",
            'A': "优秀！您的检修技术非常出色！",
            'B': "良好！继续努力可以做得更好！",
            'C': "合格！基本掌握了检修流程，还需多加练习。",
            'D': "不合格！需要加强训练！\n注意按照正确顺序使用正确的工具。"
        }
        
        self.aircraft_canvas.create_text(
            canvas_width // 2, 350,
            text=messages.get(rating, ""),
            font=('Arial', 12),
            fill='darkslategray',
            justify='center'
        )
        
        restart_btn = ttk.Button(self.aircraft_canvas, text="再来一局", 
                                 command=self._start_new_game)
        self.aircraft_canvas.create_window(
            canvas_width // 2 - 80, 450,
            window=restart_btn,
            width=120,
            height=40
        )
        
        quit_btn = ttk.Button(self.aircraft_canvas, text="退出游戏", 
                              command=self.root.quit)
        self.aircraft_canvas.create_window(
            canvas_width // 2 + 80, 450,
            window=quit_btn,
            width=120,
            height=40
        )
    
    def _show_help(self):
        """显示帮助信息"""
        help_text = """
飞机检修沙盘游戏 - 帮助说明

【游戏目标】
在限定时间内修复飞机上的所有故障，获得最高评分。

【游戏规则】
1. 点击「游戏」菜单选择「新游戏」开始
2. 从右侧工具箱选择合适的工具
3. 点击飞机上闪烁的红色区域（故障区域）
4. 在弹出的窗口中按顺序执行检修步骤
5. 使用正确的工具可以缩短时间消耗
6. 工具选择错误会被扣分并增加时间惩罚

【零件依赖关系】
某些零件需要先拆卸外部零件才能检修内部：
- 燃油管 → 需先拆卸外蒙皮
- 燃烧室 → 需先拆卸发动机护罩
- 液压泵 → 需先拆卸起落架舱门
- 线束总成 → 需先拆卸航电舱盖板

【评分标准】
- S级: 90% 以上
- A级: 75% - 89%
- B级: 60% - 74%
- C级: 40% - 59%
- D级: 40% 以下

祝您游戏愉快！
        """
        messagebox.showinfo("游戏帮助", help_text)
    
    def _show_about(self):
        """显示关于信息"""
        about_text = """
飞机检修沙盘游戏 v1.0

一款基于tkinter的交互式飞机检修模拟游戏。

技术特点:
- 纯Python标准库实现，无需额外依赖
- 面向对象设计，模块化架构
- XML配置文件驱动游戏数据
- Canvas画布实现热点区域交互

开发者: AI Assistant
日期: 2026
        """
        messagebox.showinfo("关于游戏", about_text)


def main():
    """主函数"""
    root = tk.Tk()
    
    style = ttk.Style()
    style.configure('Selected.TButton', background='lightblue')
    
    app = AircraftMaintenanceGame(root)
    
    root.mainloop()


if __name__ == "__main__":
    main()
