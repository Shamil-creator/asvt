import sys
import json
from PyQt5.QtWidgets import (QApplication, QMainWindow, QGraphicsScene, QGraphicsView,
                             QGraphicsItem, QGraphicsPathItem, QAction, QFileDialog,
                             QToolBar, QDockWidget, QTableWidget, QTableWidgetItem,
                             QMessageBox, QMenu, QWidget)  # Убрал QTableCornerButton
from PyQt5.QtCore import Qt, QPointF, QRectF
from PyQt5.QtGui import QPainter, QPen, QBrush, QColor, QPainterPath, QFont, QKeySequence

# ==========================================
# КОНФИГУРАЦИЯ И СТИЛИ
# ==========================================

COLORS = {
    'bg': QColor(40, 44, 52),           # Фон сцены
    'grid': QColor(55, 60, 70),         # Сетка
    'node_bg': QColor(33, 37, 43),      # Фон блоков
    'node_border': QColor(150, 150, 150), # Рамка блоков
    'node_sel': QColor(255, 165, 0),    # Цвет выделения (Оранжевый)
    'text': QColor(220, 220, 220),      # Текст
    'socket': QColor(97, 175, 239),     # Точки подключения (Синие)
    'wire_off': QColor(100, 100, 100),  # Провод без сигнала
    'wire_on': QColor(0, 255, 100),     # Провод с сигналом (Зеленый)
    'header': QColor(97, 175, 239)      # Заголовок блока
}

# CSS Стили для интерфейса (Темная тема)
STYLESHEET = """
QMainWindow { 
    background-color: #282c34; 
    color: #abb2bf; 
}

QWidget { 
    background-color: #282c34; 
    color: #abb2bf; 
    font-family: 'Segoe UI', sans-serif; 
}

/* Панель инструментов */
QToolBar { 
    background-color: #21252b; 
    border-bottom: 1px solid #181a1f; 
    spacing: 5px;
}

QToolButton { 
    color: #abb2bf; 
    background-color: transparent; 
    padding: 5px; 
    border-radius: 4px; 
    font-weight: bold;
}

QToolButton:hover { 
    background-color: #3e4451; 
    color: #ffffff;
}

/* Док-панель и Таблица */
QDockWidget { 
    color: #abb2bf; 
    border: 1px solid #181a1f;
}

QDockWidget::title { 
    background: #21252b; 
    text-align: center; 
    padding: 8px; 
    font-weight: bold;
}

QTableWidget { 
    background-color: #282c34; 
    gridline-color: #3e4451; 
    color: #abb2bf; 
    border: none; 
}

QHeaderView::section { 
    background-color: #21252b; 
    color: #abb2bf; 
    border: 1px solid #3e4451; 
    padding: 6px; 
    font-weight: bold;
}

/* Исправление белого угла в таблице */
QTableCornerButton::section { 
    background-color: #21252b; 
    border: 1px solid #3e4451; 
}

/* Скроллбары (Полосы прокрутки) */
QScrollBar:vertical { background: #21252b; width: 14px; margin: 0px; }
QScrollBar::handle:vertical { background: #3e4451; min-height: 20px; border-radius: 7px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }

QScrollBar:horizontal { background: #21252b; height: 14px; margin: 0px; }
QScrollBar::handle:horizontal { background: #3e4451; min-width: 20px; border-radius: 7px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0px; }
"""

# ==========================================
# КЛАССЫ ЭЛЕМЕНТОВ СХЕМЫ
# ==========================================

class Socket(QGraphicsItem):
    """
    Класс порта (кружочек), к которому подключаются провода.
    """
    def __init__(self, parent_node, is_output=False, index=0):
        super().__init__(parent_node)
        self.parent_node = parent_node
        self.is_output = is_output
        self.index = index
        self.radius = 6.0
        self.wires = []  # Список подключенных проводов

        # Расчет позиции порта на блоке
        y = 40 + (index * 22)
        x = parent_node.width if is_output else 0
        self.setPos(x, y)
        
        # Разрешаем события наведения мыши для подсветки (опционально)
        self.setAcceptHoverEvents(True)

    def boundingRect(self):
        return QRectF(-self.radius, -self.radius, self.radius * 2, self.radius * 2)

    def paint(self, painter, option, widget):
        painter.setBrush(COLORS['socket'])
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(self.boundingRect())

    def get_scene_pos(self):
        """Возвращает абсолютную позицию порта на сцене"""
        return self.scenePos()


class Wire(QGraphicsPathItem):
    """
    Класс провода, соединяющего два порта.
    """
    def __init__(self, start_socket, end_socket=None, scene=None):
        super().__init__()
        self.start_socket = start_socket
        self.end_socket = end_socket
        self.scene_ref = scene
        self.state = False  # Текущее логическое состояние (True/False)
        
        # Провод всегда под блоками
        self.setZValue(-1)
        
        # Провод можно выделять мышкой
        self.setFlag(QGraphicsItem.ItemIsSelectable)

        # Регистрируем провод в портах
        if start_socket:
            start_socket.wires.append(self)
        if end_socket:
            end_socket.wires.append(self)
        
        self.update_path()

    def update_path(self, mouse_pos=None):
        """Перерисовывает кривую линию провода"""
        if not self.start_socket:
            return

        start_pos = self.start_socket.get_scene_pos()
        
        if self.end_socket:
            end_pos = self.end_socket.get_scene_pos()
        elif mouse_pos:
            end_pos = mouse_pos
        else:
            end_pos = start_pos

        path = QPainterPath()
        path.moveTo(start_pos)
        
        # Вычисляем контрольные точки для кривой Безье
        dx = end_pos.x() - start_pos.x()
        ctrl1 = QPointF(start_pos.x() + dx * 0.5, start_pos.y())
        ctrl2 = QPointF(end_pos.x() - dx * 0.5, end_pos.y())
        
        path.cubicTo(ctrl1, ctrl2, end_pos)
        self.setPath(path)
        
        # Выбираем цвет
        if self.isSelected():
            color = COLORS['node_sel']
            width = 4
        elif self.state:
            color = COLORS['wire_on']
            width = 3
        else:
            color = COLORS['wire_off']
            width = 3
            
        pen = QPen(color)
        pen.setWidth(width)
        pen.setCapStyle(Qt.RoundCap)
        self.setPen(pen)

    def update_state(self):
        """Обновляет логическое состояние провода"""
        if self.start_socket and self.start_socket.parent_node:
            new_state = self.start_socket.parent_node.output_value
            if self.state != new_state:
                self.state = new_state
                self.update_path() # Перерисовка цвета
                
                # Если провод подключен к концу, просим целевой блок пересчитаться
                if self.end_socket:
                    self.end_socket.parent_node.calculate()
        else:
            # Если провод "висит", просто обновляем графику
            self.update_path()

    def cleanup(self):
        """Безопасное удаление провода из списков и со сцены"""
        if self.start_socket and self in self.start_socket.wires:
            self.start_socket.wires.remove(self)
        if self.end_socket and self in self.end_socket.wires:
            self.end_socket.wires.remove(self)
        
        if self.scene():
            self.scene().removeItem(self)


class GateNode(QGraphicsItem):
    """
    Базовый класс для всех логических блоков.
    """
    def __init__(self, name, inputs=2, outputs=1, scene=None):
        super().__init__()
        self.name = name
        self.width = 100
        self.height = 40 + (max(inputs, outputs) * 22) + 15
        self.scene_ref = scene
        self.inputs = []
        self.outputs = []
        self.output_value = False

        # Флаги взаимодействия
        self.setFlag(QGraphicsItem.ItemIsMovable)
        self.setFlag(QGraphicsItem.ItemIsSelectable)
        self.setFlag(QGraphicsItem.ItemSendsGeometryChanges)

        # Создание портов входа
        for i in range(inputs):
            socket = Socket(self, is_output=False, index=i)
            self.inputs.append(socket)
        
        # Создание портов выхода
        for i in range(outputs):
            socket = Socket(self, is_output=True, index=i)
            self.outputs.append(socket)

    def boundingRect(self):
        return QRectF(0, 0, self.width, self.height)

    def paint(self, painter, option, widget):
        # 1. Рисуем тело блока
        body_rect = self.boundingRect()
        path = QPainterPath()
        path.addRoundedRect(body_rect, 6, 6)
        
        painter.setBrush(COLORS['node_bg'])
        
        # Если выделен - оранжевая рамка, иначе серая
        if self.isSelected():
            pen = QPen(COLORS['node_sel'])
            pen.setWidth(2)
        else:
            pen = QPen(COLORS['node_border'])
            pen.setWidth(1)
            
        painter.setPen(pen)
        painter.drawPath(path)

        # 2. Рисуем шапку с названием
        header_height = 30
        header_rect = QRectF(0, 0, self.width, header_height)
        
        painter.setPen(Qt.NoPen)
        painter.setBrush(COLORS['header'])
        painter.drawRoundedRect(header_rect, 6, 6)
        # "Заплатка", чтобы низ шапки был плоским
        painter.drawRect(QRectF(0, header_height - 10, self.width, 10))

        # 3. Рисуем текст названия
        painter.setPen(COLORS['node_bg'])
        font = QFont("Arial", 10, QFont.Bold)
        painter.setFont(font)
        painter.drawText(header_rect, Qt.AlignCenter, self.name)

        # 4. (Только для Input/Output) Рисуем значение 0 или 1
        if self.name in ["INPUT", "OUTPUT"]:
            text_rect = QRectF(0, header_height, self.width, self.height - header_height)
            
            val_text = "1" if self.output_value else "0"
            val_color = COLORS['wire_on'] if self.output_value else COLORS['wire_off']
            
            painter.setPen(val_color)
            big_font = QFont("Courier New", 16, QFont.Bold)
            painter.setFont(big_font)
            painter.drawText(text_rect, Qt.AlignCenter, val_text)

    def contextMenuEvent(self, event):
        """Контекстное меню при нажатии правой кнопкой мыши"""
        menu = QMenu()
        delete_action = menu.addAction("Delete Gate")
        
        # Показываем меню и ждем выбора
        action = menu.exec_(event.screenPos())
        
        if action == delete_action:
            self.delete_me()

    def delete_me(self):
        """Удаляет блок и все связанные с ним провода"""
        # Удаляем провода со всех портов
        all_sockets = self.inputs + self.outputs
        for socket in all_sockets:
            # Копируем список, так как cleanup удаляет элементы из него
            for wire in list(socket.wires):
                wire.cleanup()
        
        # Удаляем сам блок со сцены
        if self.scene():
            self.scene().removeItem(self)

    def itemChange(self, change, value):
        """Вызывается при изменении состояния (например, перемещении)"""
        if change == QGraphicsItem.ItemPositionChange:
            # Обновляем все провода, привязанные к этому блоку
            for socket in self.inputs + self.outputs:
                for wire in socket.wires:
                    wire.update_path()
        return super().itemChange(change, value)

    def get_input_value(self, index):
        """Получает логическое значение с входного порта по индексу"""
        if index < len(self.inputs):
            socket = self.inputs[index]
            if socket.wires:
                # Берем значение первого провода (обычно он один)
                return socket.wires[0].state
        return False

    def calculate(self):
        """Вычисляет логику блока и передает сигнал дальше"""
        old_val = self.output_value
        
        # Запускаем специфичную логику (AND, OR и т.д.)
        self.logic()
        
        # Если значение изменилось или это вход (который меняют вручную)
        if self.output_value != old_val or self.name == "INPUT":
            self.update() # Перерисовка внешнего вида
            
            # Передаем сигнал по всем выходным проводам
            for socket in self.outputs:
                for wire in socket.wires:
                    wire.update_state()

    def logic(self):
        """Переопределяется в подклассах"""
        pass

# ==========================================
# КОНКРЕТНЫЕ ЛОГИЧЕСКИЕ БЛОКИ
# ==========================================

class AndGate(GateNode):
    def __init__(self, scene):
        super().__init__("AND", inputs=2, outputs=1, scene=scene)
    
    def logic(self):
        val1 = self.get_input_value(0)
        val2 = self.get_input_value(1)
        self.output_value = val1 and val2

class OrGate(GateNode):
    def __init__(self, scene):
        super().__init__("OR", inputs=2, outputs=1, scene=scene)
        
    def logic(self):
        val1 = self.get_input_value(0)
        val2 = self.get_input_value(1)
        self.output_value = val1 or val2

class NotGate(GateNode):
    def __init__(self, scene):
        super().__init__("NOT", inputs=1, outputs=1, scene=scene)
        
    def logic(self):
        val1 = self.get_input_value(0)
        self.output_value = not val1

class XorGate(GateNode):
    def __init__(self, scene):
        super().__init__("XOR", inputs=2, outputs=1, scene=scene)
        
    def logic(self):
        val1 = self.get_input_value(0)
        val2 = self.get_input_value(1)
        self.output_value = val1 != val2

class InputNode(GateNode):
    def __init__(self, scene):
        super().__init__("INPUT", inputs=0, outputs=1, scene=scene)
        
    def mouseDoubleClickEvent(self, event):
        """Двойной клик переключает 0 -> 1 -> 0"""
        self.output_value = not self.output_value
        self.calculate()
        super().mouseDoubleClickEvent(event)

class OutputNode(GateNode):
    def __init__(self, scene):
        super().__init__("OUTPUT", inputs=1, outputs=0, scene=scene)
        
    def logic(self):
        self.output_value = self.get_input_value(0)

# ==========================================
# ГРАФИЧЕСКАЯ СЦЕНА (CANVAS)
# ==========================================

class CircuitScene(QGraphicsScene):
    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.setBackgroundBrush(COLORS['bg'])
        self.temp_wire = None
        self.start_socket = None

    def drawBackground(self, painter, rect):
        """Рисует сетку на фоне"""
        super().drawBackground(painter, rect)
        
        # Вычисляем границы видимости
        left = int(rect.left()) - (int(rect.left()) % 20)
        top = int(rect.top()) - (int(rect.top()) % 20)
        
        points = []
        # Генерируем точки сетки с шагом 20
        for x in range(left, int(rect.right()), 20):
            for y in range(top, int(rect.bottom()), 20):
                points.append(QPointF(x, y))
        
        painter.setPen(COLORS['grid'])
        painter.drawPoints(points)

    def mousePressEvent(self, event):
        """Обработка нажатия мыши (начало создания провода)"""
        item = self.itemAt(event.scenePos(), QGraphicsView().transform())
        
        if isinstance(item, Socket):
            if item.is_output:
                # Начинаем тянуть провод от выхода
                self.start_socket = item
                self.temp_wire = Wire(item, None, self)
                self.addItem(self.temp_wire)
                # Не передаем событие дальше, чтобы не тащить блок
                return 
        
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        """Обновление позиции временного провода"""
        if self.temp_wire:
            self.temp_wire.update_path(event.scenePos())
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        """Завершение создания провода"""
        if self.temp_wire:
            item = self.itemAt(event.scenePos(), QGraphicsView().transform())
            
            # Проверяем, попали ли мы во вход другого блока
            if isinstance(item, Socket) and not item.is_output and item.parent_node != self.start_socket.parent_node:
                # Создаем постоянный провод
                new_wire = Wire(self.start_socket, item, self)
                self.addItem(new_wire)
                new_wire.update_state()
            
            # Удаляем временный провод
            self.removeItem(self.temp_wire)
            self.temp_wire = None
            self.start_socket = None
            
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        """Глобальная обработка клавиш на сцене"""
        if event.key() == Qt.Key_Delete or event.key() == Qt.Key_Backspace:
            self.main_window.delete_selected()
        else:
            super().keyPressEvent(event)

# ==========================================
# ГЛАВНОЕ ОКНО ПРИЛОЖЕНИЯ
# ==========================================

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Logic Gate Simulator Ultimate")
        self.resize(1300, 850)
        self.setStyleSheet(STYLESHEET)

        # Настройка сцены
        self.scene = CircuitScene(self)
        self.scene.setSceneRect(0, 0, 4000, 4000) # Большая область прокрутки
        
        # Настройка View (отображения)
        self.view = QGraphicsView(self.scene)
        self.view.setRenderHint(QPainter.Antialiasing) # Сглаживание
        self.view.setDragMode(QGraphicsView.RubberBandDrag) # Выделение рамкой
        self.setCentralWidget(self.view)
        
        # Создание интерфейса
        self.create_toolbar()
        self.create_dock_widget()

    def create_toolbar(self):
        toolbar = QToolBar("Tools")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)
        
        # Список действий
        actions_list = [
            ("Add AND", self.add_and),
            ("Add OR", self.add_or),
            ("Add NOT", self.add_not),
            ("Add XOR", self.add_xor),
            (None, None), # Разделитель
            ("Add Input", self.add_input),
            ("Add Output", self.add_output),
            (None, None),
            ("Delete", self.delete_selected),
            ("Clear All", self.clear_scene),
            (None, None),
            ("Truth Table", self.build_truth_table),
            (None, None),
            ("Save", self.save_circuit),
            ("Load", self.load_circuit)
        ]

        for text, func in actions_list:
            if text is None:
                toolbar.addSeparator()
            else:
                action = QAction(text, self)
                action.triggered.connect(func)
                toolbar.addAction(action)

    def create_dock_widget(self):
        """Создает боковую панель для таблицы истинности"""
        self.dock = QDockWidget("Truth Table", self)
        self.dock.setAllowedAreas(Qt.RightDockWidgetArea | Qt.BottomDockWidgetArea)
        
        self.table = QTableWidget()
        self.dock.setWidget(self.table)
        self.addDockWidget(Qt.RightDockWidgetArea, self.dock)

    # --- Функции добавления элементов ---
    def add_gate_generic(self, gate_class):
        gate = gate_class(self.scene)
        # Добавляем в центр видимой области
        center_point = self.view.mapToScene(self.view.viewport().rect().center())
        gate.setPos(center_point)
        self.scene.addItem(gate)

    def add_and(self): self.add_gate_generic(AndGate)
    def add_or(self): self.add_gate_generic(OrGate)
    def add_not(self): self.add_gate_generic(NotGate)
    def add_xor(self): self.add_gate_generic(XorGate)
    def add_input(self): self.add_gate_generic(InputNode)
    def add_output(self): self.add_gate_generic(OutputNode)

    # --- Функции управления ---
    def delete_selected(self):
        """Удаляет все выделенные элементы"""
        items = self.scene.selectedItems()
        if not items:
            return
            
        # Сначала провода, потом блоки (чтобы избежать ошибок)
        wires = [i for i in items if isinstance(i, Wire)]
        nodes = [i for i in items if isinstance(i, GateNode)]
        
        for wire in wires:
            wire.cleanup()
            
        for node in nodes:
            node.delete_me()

    def clear_scene(self):
        """Очищает всю сцену"""
        msg = QMessageBox.question(self, "Clear Scene", "Are you sure you want to delete everything?", 
                                   QMessageBox.Yes | QMessageBox.No)
        if msg == QMessageBox.Yes:
            self.scene.clear()
            self.table.clear()
            self.table.setRowCount(0)
            self.table.setColumnCount(0)

    # --- Сохранение и Загрузка ---
    def save_circuit(self):
        filename, _ = QFileDialog.getSaveFileName(self, "Save Circuit", "", "JSON Files (*.json)")
        if not filename:
            return

        data = {
            'nodes': [], 
            'wires': []
        }
        
        nodes = [item for item in self.scene.items() if isinstance(item, GateNode)]
        # Создаем словарь ID для сохранения связей
        node_to_id = {node: i for i, node in enumerate(nodes)}

        # Сохраняем блоки
        for node in nodes:
            data['nodes'].append({
                'id': node_to_id[node],
                'type': node.name,
                'x': node.x(),
                'y': node.y()
            })

        # Сохраняем провода
        wires = [item for item in self.scene.items() if isinstance(item, Wire)]
        for wire in wires:
            if wire.start_socket and wire.end_socket:
                start_node = wire.start_socket.parent_node
                end_node = wire.end_socket.parent_node
                
                data['wires'].append({
                    'start_node_id': node_to_id[start_node],
                    'start_socket_idx': wire.start_socket.index,
                    'end_node_id': node_to_id[end_node],
                    'end_socket_idx': wire.end_socket.index
                })

        try:
            with open(filename, 'w') as f:
                json.dump(data, f, indent=4)
            QMessageBox.information(self, "Success", "Circuit saved successfully!")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to save: {str(e)}")

    def load_circuit(self):
        filename, _ = QFileDialog.getOpenFileName(self, "Load Circuit", "", "JSON Files (*.json)")
        if not filename:
            return

        try:
            with open(filename, 'r') as f:
                data = json.load(f)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load file: {str(e)}")
            return

        self.scene.clear()
        id_to_node = {}

        # Восстанавливаем блоки
        for node_data in data['nodes']:
            g_type = node_data['type']
            gate = None
            
            if g_type == "AND": gate = AndGate(self.scene)
            elif g_type == "OR": gate = OrGate(self.scene)
            elif g_type == "NOT": gate = NotGate(self.scene)
            elif g_type == "XOR": gate = XorGate(self.scene)
            elif g_type == "INPUT": gate = InputNode(self.scene)
            elif g_type == "OUTPUT": gate = OutputNode(self.scene)
            
            if gate:
                gate.setPos(node_data['x'], node_data['y'])
                self.scene.addItem(gate)
                id_to_node[node_data['id']] = gate

        # Восстанавливаем провода
        for wire_data in data['wires']:
            try:
                start_node = id_to_node[wire_data['start_node_id']]
                end_node = id_to_node[wire_data['end_node_id']]
                
                start_socket = start_node.outputs[wire_data['start_socket_idx']]
                end_socket = end_node.inputs[wire_data['end_socket_idx']]
                
                wire = Wire(start_socket, end_socket, self.scene)
                self.scene.addItem(wire)
                wire.update_state()
            except KeyError:
                continue

    # --- Таблица истинности ---
    def build_truth_table(self):
        # Находим все входы и выходы
        inputs = sorted([n for n in self.scene.items() if isinstance(n, InputNode)], 
                       key=lambda x: (x.y(), x.x()))
        outputs = sorted([n for n in self.scene.items() if isinstance(n, OutputNode)], 
                        key=lambda x: (x.y(), x.x()))

        if not inputs or not outputs:
            QMessageBox.warning(self, "Warning", "Need at least 1 Input and 1 Output node.")
            return

        # Настройка заголовков
        self.table.clear()
        self.table.setColumnCount(len(inputs) + len(outputs))
        labels = [f"In {i+1}" for i in range(len(inputs))] + [f"Out {i+1}" for i in range(len(outputs))]
        self.table.setHorizontalHeaderLabels(labels)

        rows = 2 ** len(inputs)
        self.table.setRowCount(rows)

        # Сохраняем текущее состояние схемы, чтобы вернуть его после расчетов
        saved_states = [inp.output_value for inp in inputs]

        try:
            # Перебор всех комбинаций (00, 01, 10, 11 и т.д.)
            for row_idx in range(rows):
                
                # 1. Устанавливаем значения на входах
                for col_idx, inp_node in enumerate(inputs):
                    # Битовая магия для получения 0 или 1 из номера строки
                    val = bool((row_idx >> (len(inputs) - 1 - col_idx)) & 1)
                    inp_node.output_value = val
                    
                    # Пишем в таблицу
                    text = "1" if val else "0"
                    item = QTableWidgetItem(text)
                    item.setTextAlignment(Qt.AlignCenter)
                    self.table.setItem(row_idx, col_idx, item)

                # 2. "Прогоняем" сигнал по схеме
                # Делаем несколько проходов, чтобы сигнал успел дойти от начала до конца
                # (количество проходов = количество элементов + запас)
                cycles = len(self.scene.items()) + 2
                for _ in range(cycles):
                    for item in self.scene.items():
                        if isinstance(item, GateNode):
                            item.calculate()

                # 3. Считываем результаты с выходов
                for col_idx, out_node in enumerate(outputs):
                    val = out_node.output_value
                    text = "1" if val else "0"
                    item = QTableWidgetItem(text)
                    item.setTextAlignment(Qt.AlignCenter)
                    
                    # Подсветка активных выходов
                    if val:
                        item.setBackground(COLORS['wire_on'])
                        item.setForeground(Qt.black)
                        item.setFont(QFont("Arial", 10, QFont.Bold))
                    
                    self.table.setItem(row_idx, len(inputs) + col_idx, item)

        finally:
            # Восстанавливаем состояние как было до нажатия кнопки
            for idx, inp_node in enumerate(inputs):
                inp_node.output_value = saved_states[idx]
            
            # Финальный пересчет для обновления графики
            for item in self.scene.items():
                if isinstance(item, GateNode):
                    item.calculate()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    
    # Настройка шрифта для всего приложения
    font = QFont("Segoe UI", 10)
    app.setFont(font)
    
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())
