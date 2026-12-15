import ast
import json
import operator
import os

from kivy.lang import Builder
from kivy.metrics import dp
from kivy.uix.screenmanager import ScreenManager, Screen, SlideTransition
from kivymd.app import MDApp
from kivymd.uix.button import MDRaisedButton
from kivymd.uix.list import TwoLineListItem

KV = """
ScreenManager:
    Screen:
        name: "calc"
        MDBoxLayout:
            orientation: "vertical"
            MDTopAppBar:
                title: "Calculadora"
                right_action_items: [["history", lambda x: app.open_history()]]
            MDBoxLayout:
                orientation: "vertical"
                size_hint_y: 0.28
                padding: dp(16)
                MDLabel:
                    id: expr
                    text: ""
                    halign: "right"
                    valign: "bottom"
                    font_style: "H5"
                    theme_text_color: "Secondary"
                MDLabel:
                    id: result
                    text: "0"
                    halign: "right"
                    valign: "bottom"
                    font_style: "H3"
            MDGridLayout:
                id: keypad
                cols: 4
                spacing: dp(8)
                padding: dp(12)

    Screen:
        name: "history"
        MDBoxLayout:
            orientation: "vertical"
            MDTopAppBar:
                title: "Historial"
                left_action_items: [["arrow-left", lambda x: app.close_history()]]
                right_action_items: [["delete", lambda x: app.clear_history()]]
            ScrollView:
                MDList:
                    id: hist_list
"""

OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _eval(node):
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        return OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in OPS:
        return OPS[type(node.op)](_eval(node.operand))
    raise ValueError("Expresión no válida")


def calcular(expr):
    """Evalúa la expresión de forma segura (sin usar eval)."""
    limpia = (
        expr.replace("×", "*")
        .replace("÷", "/")
        .replace("−", "-")
        .replace("%", "/100")
    )
    return _eval(ast.parse(limpia, mode="eval"))


def formatear(valor):
    if isinstance(valor, float):
        if valor.is_integer():
            return str(int(valor))
        return f"{valor:.10f}".rstrip("0").rstrip(".")
    return str(valor)


class CalculadoraApp(MDApp):
    expr = ""
    acaba_de_calcular = False
    historial = []

    def build(self):
        self.theme_cls.primary_palette = "Indigo"
        self.theme_cls.theme_style = "Dark"
        self.root_widget = Builder.load_string(KV)
        return self.root_widget

    # ---------- Ciclo de vida ----------
    def on_start(self):
        self.cargar_historial()
        self.crear_teclado()

    @property
    def ruta_historial(self):
        return os.path.join(self.user_data_dir, "historial.json")

    def cargar_historial(self):
        try:
            with open(self.ruta_historial, "r", encoding="utf-8") as f:
                self.historial = json.load(f)
        except (OSError, ValueError):
            self.historial = []

    def guardar_historial(self):
        try:
            os.makedirs(self.user_data_dir, exist_ok=True)
            with open(self.ruta_historial, "w", encoding="utf-8") as f:
                json.dump(self.historial, f, ensure_ascii=False)
        except OSError:
            pass

    # ---------- Teclado ----------
    def crear_teclado(self):
        teclas = [
            "C", "DEL", "%", "÷",
            "7", "8", "9", "×",
            "4", "5", "6", "-",
            "1", "2", "3", "+",
            "±", "0", ".", "=",
        ]
        grid = self.root.get_screen("calc").ids.keypad
        for t in teclas:
            if t == "=":
                color = self.theme_cls.primary_color
            elif t in ("C", "DEL", "%", "÷", "×", "-", "+"):
                color = (0.25, 0.27, 0.45, 1)
            else:
                color = (0.17, 0.17, 0.19, 1)
            grid.add_widget(
                MDRaisedButton(
                    text=t,
                    font_size="24sp" if t == "DEL" else "26sp",
                    size_hint=(1, 1),
                    md_bg_color=color,
                    on_release=lambda btn: self.presionar(btn.text),
                )
            )

    def presionar(self, tecla):
        if tecla == "C":
            self.expr = ""
            self.acaba_de_calcular = False
        elif tecla == "DEL":
            self.expr = self.expr[:-1]
        elif tecla == "=":
            self.calcular_final()
            return
        elif tecla == "±":
            self.cambiar_signo()
        elif tecla in ("÷", "×", "-", "+"):
            self.agregar_operador(tecla)
        else:
            if self.acaba_de_calcular and tecla != "%":
                self.expr = ""
            self.acaba_de_calcular = False
            if tecla == "." and not self.puede_punto():
                return
            self.expr += tecla
        self.actualizar_pantalla()

    def agregar_operador(self, op):
        self.acaba_de_calcular = False
        if not self.expr:
            if op == "-":
                self.expr = "-"
            return
        if self.expr[-1] in ("÷", "×", "-", "+"):
            self.expr = self.expr[:-1] + op
        else:
            self.expr += op

    def puede_punto(self):
        actual = ""
        for c in reversed(self.expr):
            if c in ("÷", "×", "-", "+", "%"):
                break
            actual = c + actual
        return "." not in actual

    def cambiar_signo(self):
        if not self.expr:
            return
        if self.expr.startswith("-"):
            self.expr = self.expr[1:]
        else:
            self.expr = "-" + self.expr

    # ---------- Cálculo ----------
    def calcular_final(self):
        if not self.expr:
            return
        try:
            valor = formatear(calcular(self.expr))
        except ZeroDivisionError:
            self.mostrar_resultado("No se puede dividir entre 0")
            return
        except Exception:
            self.mostrar_resultado("Error")
            return
        self.historial.insert(0, {"expr": self.expr, "res": valor})
        self.historial = self.historial[:100]
        self.guardar_historial()
        pantalla = self.root.get_screen("calc").ids
        pantalla.expr.text = self.expr + " ="
        pantalla.result.text = valor
        self.expr = valor
        self.acaba_de_calcular = True

    def mostrar_resultado(self, texto):
        self.root.get_screen("calc").ids.result.text = texto
        self.expr = ""

    def actualizar_pantalla(self):
        ids = self.root.get_screen("calc").ids
        ids.expr.text = self.expr
        try:
            ids.result.text = formatear(calcular(self.expr)) if self.expr else "0"
        except Exception:
            pass

    # ---------- Historial ----------
    def open_history(self):
        self.refrescar_historial()
        self.root.transition = SlideTransition(direction="left")
        self.root.current = "history"

    def close_history(self):
        self.root.transition = SlideTransition(direction="right")
        self.root.current = "calc"

    def refrescar_historial(self):
        lista = self.root.get_screen("history").ids.hist_list
        lista.clear_widgets()
        for item in self.historial:
            lista.add_widget(
                TwoLineListItem(
                    text=f"= {item['res']}",
                    secondary_text=item["expr"],
                    on_release=lambda w, it=item: self.reusar(it),
                )
            )

    def reusar(self, item):
        self.expr = item["res"]
        self.acaba_de_calcular = True
        self.actualizar_pantalla()
        self.close_history()

    def clear_history(self):
        self.historial = []
        self.guardar_historial()
        self.refrescar_historial()


if __name__ == "__main__":
    CalculadoraApp().run()
