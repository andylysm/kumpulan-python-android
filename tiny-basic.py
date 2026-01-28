import re
import math
import time
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.core.window import Window
from kivy.utils import get_color_from_hex

Window.softinput_mode = 'below_target'

class TinyBasicEngine:
    def __init__(self, ui_app):
        self.program = {} 
        self.vars = {}
        self.ui_app = ui_app
        self.pc = 0
        self.loops = {}
        self.is_running = False
        self.waiting_input = False
        self.input_var = ""
        self.start_time = 0

    def format_code_colors(self, text):
        # Bersihkan tag warna sebelum mewarnai ulang agar tidak double
        clean_text = re.sub(r'\[/?color.*?\]', '', text)
        clean_text = re.sub(r'("[^"]*")', r'[color=00ff00]\1[/color]', clean_text)
        clean_text = re.sub(r'(\b\d+\b)', r'[color=ffa500]\1[/color]', clean_text)
        kw_list = ["PRINT", "CLS", "LIST", "RUN", "NEW", "LET", "FOR", "TO", "NEXT", "IF", "THEN", "GOTO", "INPUT"]
        for kw in kw_list:
            clean_text = re.sub(rf'\b{kw}\b', rf'[color=00ffff]{kw}[/color]', clean_text, flags=re.IGNORECASE)
        return clean_text

    def execute_line(self, line_text):
        line_text = line_text.strip()
        if not line_text: return ""
        u_line = line_text.upper()
        if u_line == "NEW": self.program.clear(); self.vars.clear(); return "OK - Bersih"
        if u_line == "CLS": self.ui_app.clear_screen_action(); return ""
        if u_line == "LIST":
            if not self.program: return "Kosong"
            return "\n".join([f"{n} {self.program[n]}" for n in sorted(self.program.keys())])
        if u_line == "RUN": 
            self.run_program()
            return None
        match = re.match(r'^(\d+)\s+(.*)', line_text)
        if match:
            self.program[int(match.group(1))] = match.group(2)
            return ""
        return self.interpret(line_text)

    def run_program(self, start_from_pc=0):
        # Jika bukan lanjut dari INPUT, reset PC
        if start_from_pc == 0: self.pc = 0
        
        sorted_lines = sorted(self.program.keys())
        self.is_running = True
        
        while self.pc < len(sorted_lines):
            line_num = sorted_lines[self.pc]
            line_code = self.program[line_num]
            
            if line_code.strip().upper().startswith("INPUT "):
                m = re.match(r'INPUT\s+"([^"]*)"\s*,\s*(\w+)', line_code, re.IGNORECASE)
                if m:
                    prompt, var = m.groups()
                    self.ui_app.add_msg(prompt)
                    self.input_var = var.upper()
                    self.waiting_input = True
                    self.pc += 1
                    return
            
            res = self.interpret(line_code)
            if res == "SIGNAL_CLS": self.ui_app.clear_screen_action()
            elif isinstance(res, str) and res.startswith("GOTO:"):
                target = int(res.split(":")[1])
                if target in sorted_lines:
                    self.pc = sorted_lines.index(target); continue
            elif res is not None and res != "": 
                self.ui_app.add_msg(str(res))
            self.pc += 1
            
        if self.start_time > 0:
            diff = time.time() - self.start_time
            self.ui_app.add_msg(f"\n[color=00ff00]Waktu: {round(diff, 4)} detik[/color]")
            self.start_time = 0

        self.ui_app.add_msg("--- Selesai ---")
        self.is_running = False

    def interpret(self, code):
        c = code.strip(); u = c.upper()
        math_env = {"sqrt": math.sqrt, "int": int}
        if u.startswith("PRINT "):
            try: return eval(c[6:].strip(), math_env, self.vars)
            except: return c[6:].strip().replace('"', '')
        if "=" in c and "IF " not in u and "FOR " not in u:
            try:
                parts = c.split("=")
                var = parts[0].replace("LET", "").strip().upper()
                self.vars[var] = eval(parts[1].strip(), math_env, self.vars)
                return ""
            except: return "Error Math"
        if u.startswith("IF "):
            t_pos = u.find(" THEN ")
            if t_pos != -1:
                cond = c[3:t_pos].strip().replace("=", "==").replace("====", "==")
                action = c[t_pos + 6:].strip()
                try:
                    if eval(cond, math_env, self.vars): return self.interpret(action)
                    return ""
                except: return "Error IF"
        if u.startswith("FOR "):
            m = re.match(r'FOR (\w+)\s*=\s*(.*) TO (.*)', c, re.IGNORECASE)
            if m:
                v = m.group(1).upper()
                start = int(eval(m.group(2), math_env, self.vars))
                end = int(eval(m.group(3), math_env, self.vars))
                self.vars[v] = start
                step = -1 if start > end else 1
                self.loops[v] = {"pc": self.pc, "end": end, "step": step}
            return ""
        if u.startswith("NEXT "):
            v = c[5:].strip().upper()
            if v in self.loops:
                s = self.loops[v]["step"]
                self.vars[v] += s
                cont = (self.vars[v] >= self.loops[v]["end"]) if s == -1 else (self.vars[v] <= self.loops[v]["end"])
                if cont: self.pc = self.loops[v]["pc"]
            return ""
        if u.startswith("GOTO "): return "GOTO:" + c[5:].strip()
        if u == "CLS": return "SIGNAL_CLS"
        return ""

class ChatBubble(Label):
    def __init__(self, text, raw_text, input_field, is_code=False, engine=None, **kwargs):
        super().__init__(**kwargs)
        self.input_field = input_field
        # Bersihkan tag warna agar saat di-klik tidak muncul [color...]
        self.raw_clean = re.sub(r'\[/?color.*?\]', '', raw_text)
        self.markup = True
        self.text = engine.format_code_colors(raw_text) if is_code and engine else text
        self.size_hint = (None, None); self.width = Window.width * 0.9
        self.text_size = (self.width - 40, None); self.texture_update()
        self.height = self.texture_size[1] + 30
    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos): self.input_field.text = self.raw_clean; return True

class TinyBasicApp(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs); self.orientation = 'vertical'; self.engine = TinyBasicEngine(self)
        self.scroll = ScrollView(size_hint=(1, 0.6))
        self.chat_list = BoxLayout(orientation='vertical', size_hint_y=None, spacing=5, padding=10)
        self.chat_list.bind(minimum_height=self.chat_list.setter('height'))
        self.scroll.add_widget(self.chat_list); self.add_widget(self.scroll)
        ctrl = BoxLayout(size_hint_y=None, height=350, padding=5, spacing=5)
        self.txt_input = TextInput(multiline=True, font_size='18sp', size_hint_x=0.7)
        menu = GridLayout(cols=1, spacing=2, size_hint_x=0.3)
        btns = [("SEND", "#075E54", self.send_command), ("LIST", "#2980b9", lambda x: self.quick_cmd("LIST")),
                ("RUN", "#27ae60", lambda x: self.quick_cmd("RUN")), ("PRIMA", "#e67e22", self.load_prima),
                ("NEW", "#c0392b", lambda x: self.quick_cmd("NEW"))]
        for n, c, f in btns:
            b = Button(text=n, background_normal='', background_color=get_color_from_hex(c), font_size='14sp', bold=True)
            b.bind(on_release=f); menu.add_widget(b)
        ctrl.add_widget(self.txt_input); ctrl.add_widget(menu); self.add_widget(ctrl)

    def load_prima(self, instance):
        self.txt_input.text = "10 CLS\n20 INPUT \"MASUKAN ANGKA TERBESAR: \", M\n30 C = 0\n40 FOR N = M TO 2\n50 P = 1\n60 FOR I = 2 TO int(sqrt(N))\n70 IF N % I = 0 THEN P = 0\n80 NEXT I\n90 IF P = 1 THEN IF C < 5 THEN PRINT N\n100 IF P = 1 THEN C = C + 1\n110 NEXT N"

    def add_msg(self, msg, is_code=False):
        self.chat_list.add_widget(ChatBubble(text=msg, raw_text=msg, input_field=self.txt_input, is_code=is_code, engine=self.engine))

    def clear_screen_action(self): self.chat_list.clear_widgets()

    def quick_cmd(self, cmd):
        res = self.engine.execute_line(cmd)
        self.add_msg(f"> {cmd}")
        if res: self.add_msg(res, is_code=(cmd.upper()=="LIST"))

    def send_command(self, instance):
        t = self.txt_input.text.strip(); self.txt_input.text = ""
        if not t: return
        
        # 1. MODE INPUT (Menunggu angka setelah RUN)
        if self.engine.waiting_input:
            self.engine.start_time = time.time()
            try:
                self.engine.vars[self.engine.input_var] = int(t)
                self.engine.waiting_input = False
                self.add_msg(f"[color=ffff00]{t}[/color]")
                self.engine.run_program(start_from_pc=self.engine.pc)
            except: self.add_msg("Error: Masukkan angka!")
            return
        
        # 2. MODE AUTO-HITUNG (Ketik angka langsung)
        if t.isdigit() and self.engine.program:
            self.clear_screen_action()
            self.add_msg(f"[color=ffff00]> Auto-Hitung: {t}[/color]")
            
            # WAJIB RESET TOTAL BIAR GAK ZONK!
            self.engine.vars = {"M": int(t), "C": 0} 
            self.engine.loops = {} 
            self.engine.pc = 3 # Lompat ke baris 40 (FOR N)
            self.engine.start_time = time.time()
            
            self.add_msg(f"5 BIL PRIMA TERBESAR DARI {t}:")
            self.engine.run_program(start_from_pc=3) 
            return

        # 3. PERINTAH LAIN
        self.add_msg(t, is_code=True)
        for l in t.split('\n'): self.engine.execute_line(l)

class BasicApp(App):
    def build(self): return TinyBasicApp()

if __name__ == '__main__':
    BasicApp().run()
