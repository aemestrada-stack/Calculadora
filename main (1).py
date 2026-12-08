"""
Calculadora con historial - Kivy + KivyMD 1.2.0
Instalar:  pip install kivy kivymd==1.2.0
Ejecutar:  python main.py
"""
import ast
import json
import operator
import os
import re

from kivy.core.window import Window
from kivy.lang import Builder
from kivy.metrics import dp
from kivy.utils import platform
from kivymd.app import MDApp
from kivymd.uix.button import MDRaisedButton
from kivymd.uix.list import TwoLineListItem

# En escritorio simulamos el tamaño de un teléfono
if platform not in ("android", "ios"):
    Window.size = (400, 750)

KV = """
ScreenManager:

    MDScreen:
        name: "calc"

        MDBoxLayout:
            orientation: "vertical"

            MDTopAppBar:
                title: "Calculadora"
                right_action_items: [["history", lambda x: app.show_history()]]

            MDBoxLayout:
                orientation: "vertical"
                padding: dp(16)
                size_hint_y: 0.28

                MDLabel:
                    id: expr_label
                    text: ""
                    halign: "right"
                    valign: "bottom"
                    theme_text_color: "Secondary"
                    font_style: "H5"

                MDLabel:
                    id: result_label
                    text: "0"
                    halign: "right"
                    valign: "middle"
                    font_style: "H3"

            MDGridLayout:
                id: keypad
                cols: 4
                padding: dp(8)
                spacing: dp(8)

    MDScreen:
        name: "history"

        MDBoxLayout:
            orientation: "vertical"

            MDTopAppBar:
                title: "Historial"
                left_action_items: [["arrow-left", lambda x: app.show_calc()]]
                right_action_items: [["delete", lambda x: app.clear_history()]]

            ScrollView:
                MDList:
                    id: hist_list
"""

# Evaluador seguro (no usa eval)
OPERADORES = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}


def evaluar(nodo):
    if isinstance(nodo, ast.Expression):
        return evaluar(nodo.body)
    if isinstance(nodo, ast.Constant) and isinstance(nodo.value, (int, float)):
        return nodo.value
    if isinstance(nodo, ast.BinOp) and type(nodo.op) in OPERADORES:
        return OPERADORES[type(nodo.op)](evaluar(nodo.left), evaluar(nodo.right))
    if isinstance(nodo, ast.UnaryOp) and isinstance(nodo.op, (ast.USub, ast.UAdd)):
        valor = evaluar(nodo.operand)
        return -valor if isinstance(nodo.op, ast.USub) else valor
    raise ValueError("Expresión no válida")


def calcular(expresion: str) -> str:
    """Convierte la expresión visible a Python y devuelve el resultado como texto."""
    codigo = expresion.replace("×", "*").replace("÷", "/").replace("%", "/100")
    resultado = evaluar(ast.parse(codigo, mode="eval"))
    if isinstance(resultado, float) and resultado.is_integer():
        resultado = int(resultado)
    if isinstance(resultado, float):
        return f"{resultado:.10g}"
    return str(resultado)


class CalculadoraApp(MDApp):
    OPS = "+-×÷"

    def build(self):
        self.theme_cls.theme_style = "Dark"
        self.theme_cls.primary_palette = "Orange"
        self.expr = ""
        self.recien_calculado = False
        self.historial = []
        return Builder.load_string(KV)

    # ---------- Inicio ----------
    def on_start(self):
        self.crear_teclado()
        self.cargar_historial()

    def crear_teclado(self):
        teclas = [
            "C", "⌫", "%", "÷",
            "7", "8", "9", "×",
            "4", "5", "6", "-",
            "1", "2", "3", "+",
            "±", "0", ".", "=",
        ]
        grid = self.root.ids.keypad
        for t in teclas:
            es_op = t in ("÷", "×", "-", "+", "=")
            boton = MDRaisedButton(
                text=t,
                size_hint=(1, 1),
                font_size=dp(26),
                md_bg_color=(
                    self.theme_cls.primary_color if es_op else (0.2, 0.2, 0.2, 1)
                ),
            )
            boton.bind(on_release=lambda b, tecla=t: self.presionar(tecla))
            grid.add_widget(boton)

    # ---------- Lógica del teclado ----------
    def presionar(self, tecla):
        if tecla == "C":
            self.expr = ""
            self.recien_calculado = False
        elif tecla == "⌫":
            self.expr = self.expr[:-1]
            self.recien_calculado = False
        elif tecla == "=":
            self.igual()
            return
        elif tecla == "±":
            self.cambiar_signo()
        elif tecla in self.OPS:
            self.agregar_operador(tecla)
        elif tecla == "%":
            if self.expr and self.expr[-1].isdigit():
                self.expr += "%"
        elif tecla == ".":
            self.agregar_punto()
        else:  # dígito
            if self.recien_calculado:
                self.expr = ""
                self.recien_calculado = False
            self.expr += tecla

        self.actualizar_pantalla()

    def agregar_operador(self, op):
        self.recien_calculado = False
        if not self.expr:
            if op == "-":
                self.expr = "-"
            return
        if self.expr[-1] in self.OPS:
            self.expr = self.expr[:-1] + op  # reemplaza el operador anterior
        elif self.expr != "-":
            self.expr += op

    def agregar_punto(self):
        if self.recien_calculado:
            self.expr = ""
            self.recien_calculado = False
        actual = re.split(r"[+\-×÷]", self.expr)[-1]
        if "." in actual:
            return
        self.expr += "0." if actual == "" else "."

    def cambiar_signo(self):
        m = re.search(r"\d+\.?\d*%?$", self.expr)
        if not m:
            return
        antes = self.expr[: m.start()]
        if antes.endswith("-") and (len(antes) == 1 or antes[-2] in "+×÷-"):
            self.expr = antes[:-1] + m.group()
        else:
            self.expr = antes + "-" + m.group()

    def igual(self):
        if not self.expr or self.expr[-1] in self.OPS:
            return
        try:
            resultado = calcular(self.expr)
        except ZeroDivisionError:
            self.root.ids.result_label.text = "No se puede dividir entre 0"
            return
        except Exception:
            self.root.ids.result_label.text = "Error"
            return

        self.historial.insert(0, {"expr": self.expr, "res": resultado})
        self.historial = self.historial[:100]  # máximo 100 operaciones
        self.guardar_historial()

        self.root.ids.expr_label.text = self.expr
        self.root.ids.result_label.text = resultado
        self.expr = resultado
        self.recien_calculado = True

    def actualizar_pantalla(self):
        ids = self.root.ids
        ids.expr_label.text = self.expr
        # Vista previa del resultado mientras se escribe
        try:
            if self.expr and self.expr[-1] not in self.OPS:
                ids.result_label.text = calcular(self.expr)
            else:
                ids.result_label.text = "" if self.expr else "0"
        except Exception:
            ids.result_label.text = ""

    # ---------- Historial ----------
    @property
    def archivo_historial(self):
        return os.path.join(self.user_data_dir, "historial.json")

    def cargar_historial(self):
        try:
            with open(self.archivo_historial, "r", encoding="utf-8") as f:
                self.historial = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            self.historial = []

    def guardar_historial(self):
        try:
            with open(self.archivo_historial, "w", encoding="utf-8") as f:
                json.dump(self.historial, f, ensure_ascii=False)
        except OSError:
            pass

    def show_history(self):
        lista = self.root.ids.hist_list
        lista.clear_widgets()
        for item in self.historial:
            lista.add_widget(
                TwoLineListItem(
                    text=item["res"],
                    secondary_text=item["expr"],
                    on_release=lambda w, r=item["res"]: self.usar_resultado(r),
                )
            )
        self.root.transition.direction = "left"
        self.root.current = "history"

    def show_calc(self):
        self.root.transition.direction = "right"
        self.root.current = "calc"

    def usar_resultado(self, resultado):
        """Al tocar un elemento del historial, se reutiliza su resultado."""
        self.expr = resultado
        self.recien_calculado = False
        self.actualizar_pantalla()
        self.show_calc()

    def clear_history(self):
        self.historial = []
        self.guardar_historial()
        self.root.ids.hist_list.clear_widgets()


if __name__ == "__main__":
    CalculadoraApp().run()
