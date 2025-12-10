
from kivy.app import App
from kivy.lang import Builder
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.properties import ObjectProperty

import os
import json
import datetime
import logging
import time
from kivy.core.window import Window

class MenuScreen(Screen):
    pass

class MenuItemsScreen(Screen):
    """Pantalla que muestra los items del menú. Seleccionar un item prepara el pedido en la pantalla Mesero."""
    def view_item(self, item_name):
        try:
            App.get_running_app().record_event('Métrica 1: Selección Menú', {'item': item_name})
        except Exception:
            pass
        # Navegar a la pantalla mesero y prellenar el campo de pedido
        sm = self.manager
        mesero = sm.get_screen('mesero')
        try:
            # Si existe el campo pedido_input en ids del mesero, rellenarlo
            if 'pedido_input' in mesero.ids:
                mesero.ids['pedido_input'].text = item_name
        except Exception:
            pass
        sm.current = 'mesero'

class LoginScreen(Screen):
    def login(self):
        email = self.ids.login_email.text.strip()
        password = self.ids.login_password.text.strip()
        msg_label = self.ids.login_msg
        if not email or '@' not in email:
            msg_label.text = 'Introduce un correo válido.'
            return
        if not password:
            msg_label.text = 'Introduce la contraseña.'
            return
        # Intentar leer users.json
        try:
            users_path = os.path.join(os.path.dirname(__file__), 'users.json')
            users = {}
            if os.path.exists(users_path):
                with open(users_path, 'r', encoding='utf-8') as f:
                    users = json.load(f)
            # comprobar usuario
            if email in users and users[email] == password:
                App.get_running_app().record_event('Métrica 1: Login', {'email': email})
                msg_label.text = ''
                self.manager.current = 'menu'
            else:
                msg_label.text = 'Usuario o contraseña incorrectos.'
                App.get_running_app().record_event('Métrica 1: Login Fallido', {'email': email})
        except Exception as e:
            msg_label.text = 'Error al leer usuarios.'
            print('Error login:', e)

class RegisterScreen(Screen):
    def register(self):
        email = self.ids.reg_email.text.strip()
        password = self.ids.reg_password.text.strip()
        password_confirm = self.ids.reg_password_confirm.text.strip()
        msg_label = self.ids.reg_msg
        if not email or '@' not in email:
            msg_label.text = 'Introduce un correo válido.'
            return
        if len(password) < 6:
            msg_label.text = 'La contraseña debe tener al menos 6 caracteres.'
            return
        if password != password_confirm:
            msg_label.text = 'Las contraseñas no coinciden.'
            return
        try:
            users_path = os.path.join(os.path.dirname(__file__), 'users.json')
            users = {}
            if os.path.exists(users_path):
                with open(users_path, 'r', encoding='utf-8') as f:
                    users = json.load(f)
            if email in users:
                msg_label.text = 'Usuario ya registrado.'
                App.get_running_app().record_event('Métrica 1: Registro Fallido', {'email': email})
                return
            users[email] = password
            with open(users_path, 'w', encoding='utf-8') as f:
                json.dump(users, f, ensure_ascii=False, indent=2)
            App.get_running_app().record_event('Métrica 1: Registro', {'email': email})
            msg_label.text = 'Registrado correctamente. Puedes iniciar sesión.'
        except Exception as e:
            msg_label.text = 'Error al guardar usuario.'
            print('Error register:', e)

class MeseroScreen(Screen):
    def enviar_pedido(self):
        mesa = self.ids.mesa_input.text
        pedido = self.ids.pedido_input.text
        if mesa and pedido:
            # generar número de orden único desde la app
            app = App.get_running_app()
            order_id = getattr(app, '_next_order_id', 1)
            try:
                app._next_order_id = order_id + 1
            except Exception:
                pass
            chef_screen = self.manager.get_screen('chef')
            chef_screen.agregar_pedido(mesa, pedido, order_id)
            self.ids.mesa_input.text = ''
            self.ids.pedido_input.text = ''
            # Registrar métrica de envío de pedido incluyendo order_id
            try:
                App.get_running_app().record_event('Métrica 1: Enviar Pedido', {'mesa': mesa, 'pedido': pedido, 'order_id': order_id})
            except Exception:
                pass
            # Mostrar confirmación si hay un label para ello
            try:
                if 'mes_msg' in self.ids:
                    self.ids['mes_msg'].text = f'Orden #{order_id} enviada.'
            except Exception:
                pass
    def go_back(self):
        self.manager.current = 'menu'

class ChefScreen(Screen):
    def agregar_pedido(self, mesa, pedido, order_id=None):
        pedidos_layout = self.ids.pedidos_layout
        from kivy.uix.label import Label
        if order_id is not None:
            text = f"Orden #{order_id} - Mesa {mesa}: {pedido}"
        else:
            text = f"Mesa {mesa}: {pedido}"
        pedidos_layout.add_widget(Label(text=text, font_size=18))
    def go_back(self):
        self.manager.current = 'menu'

class PlatoListoApp(App):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Configurar logger de métricas: escribe JSON en metrics.log
        try:
            metrics_path = os.path.join(os.path.dirname(__file__), 'metrics.log')
            self.metrics_logger = logging.getLogger('plato_listo_metrics')
            self.metrics_logger.setLevel(logging.INFO)
            # Evitar añadir múltiples handlers si el logger ya fue configurado
            if not any(isinstance(h, logging.FileHandler) and getattr(h, 'baseFilename', None) == os.path.abspath(metrics_path) for h in self.metrics_logger.handlers):
                fh = logging.FileHandler(metrics_path, encoding='utf-8')
                fh.setLevel(logging.INFO)
                # El mensaje será el JSON ya formateado por record_event
                fh.setFormatter(logging.Formatter('%(message)s'))
                self.metrics_logger.addHandler(fh)
        except Exception as e:
            print('No se pudo configurar logger de métricas:', e)
        # flag para sesión de invitado
        self.guest_session = False
        # contador para numerar órdenes
        self._next_order_id = 1

    def build(self):
        # Asegurar un color de fondo legible (evita que la ventana sea totalmente negra)
        try:
            Window.clearcolor = (0.97, 0.97, 0.97, 1)  # fondo gris claro
        except Exception:
            pass

        try:
            Builder.load_file("main.kv")
        except Exception as e:
            print('Warning: fallo al cargar main.kv — se continúa sin KV:', e)
            kv_ok = False
        else:
            kv_ok = True
        sm = ScreenManager()
        sm.add_widget(LoginScreen(name='login'))
        sm.add_widget(RegisterScreen(name='register'))
        sm.add_widget(MenuScreen(name='menu'))
        sm.add_widget(MenuItemsScreen(name='menu_items'))
        sm.add_widget(MeseroScreen(name='mesero'))
        sm.add_widget(ChefScreen(name='chef'))

        # Si el KV falló, construimos una UI mínima por código para que la app sea usable
        if not kv_ok:
            from kivy.uix.boxlayout import BoxLayout
            from kivy.uix.label import Label
            from kivy.uix.textinput import TextInput
            from kivy.uix.button import Button
            from kivy.uix.gridlayout import GridLayout
            from types import SimpleNamespace

            # Login fallback
            login = sm.get_screen('login')
            login_layout = BoxLayout(orientation='vertical', spacing=10, padding=12)
            # Inputs más pequeños y centrados
            email = TextInput(hint_text='Correo electrónico', multiline=False,
                              size_hint=(0.8, None), height=36, pos_hint={'center_x': 0.5}, font_size=16,
                              background_color=(1,1,1,1))
            password = TextInput(hint_text='Contraseña', password=True, multiline=False,
                                 size_hint=(0.8, None), height=36, pos_hint={'center_x': 0.5}, font_size=16,
                                 background_color=(1,1,1,1))
            msg = Label(text='', size_hint=(0.8, None), height=24, pos_hint={'center_x': 0.5})
            # Botones con estilo (color, texto blanco, tamaño fijo)
            btn_login = Button(text='Iniciar sesión', size_hint=(0.6, None), height=44, pos_hint={'center_x': 0.5},
                               background_normal='', background_color=(0.12, 0.6, 0.95, 1), color=(1,1,1,1), font_size=16)
            btn_register = Button(text='Registrarse', size_hint=(0.6, None), height=44, pos_hint={'center_x': 0.5},
                                  background_normal='', background_color=(0.2, 0.2, 0.2, 1), color=(1,1,1,1), font_size=16)
            btn_guest = Button(text='Entrar como invitado', size_hint=(0.6, None), height=40, pos_hint={'center_x': 0.5},
                               background_normal='', background_color=(0.95,0.6,0.12,1), color=(1,1,1,1), font_size=14)
            # Título de la app encima del formulario de inicio de sesión
            title_lbl = Label(text='Plato Listo', font_size=32, size_hint=(1, None), height=56)
            login_layout.add_widget(title_lbl)
            login_layout.add_widget(Label(text='Iniciar sesión'))
            login_layout.add_widget(email)
            login_layout.add_widget(password)
            login_layout.add_widget(msg)
            login_layout.add_widget(btn_login)
            login_layout.add_widget(btn_register)
            login_layout.add_widget(btn_guest)
            login.clear_widgets()
            login.add_widget(login_layout)
            # Exponer ids simulados para métodos existentes (usar dict para compatibilidad con Kivy)
            login.ids = {'login_email': email, 'login_password': password, 'login_msg': msg}
            btn_login.bind(on_press=lambda *_: login.login())
            btn_register.bind(on_press=lambda *_: setattr(sm, 'current', 'register'))
            btn_guest.bind(on_press=lambda *_: App.get_running_app().start_guest_session())

            # Register fallback
            reg = sm.get_screen('register')
            reg_layout = BoxLayout(orientation='vertical', spacing=10, padding=12)
            reg_email = TextInput(hint_text='Correo electrónico', multiline=False,
                                  size_hint=(0.8, None), height=36, pos_hint={'center_x': 0.5}, font_size=16)
            reg_password = TextInput(hint_text='Contraseña', password=True, multiline=False,
                                     size_hint=(0.8, None), height=36, pos_hint={'center_x': 0.5}, font_size=16)
            reg_password_confirm = TextInput(hint_text='Confirmar contraseña', password=True, multiline=False,
                                             size_hint=(0.8, None), height=36, pos_hint={'center_x': 0.5}, font_size=16)
            reg_msg = Label(text='', size_hint=(0.8, None), height=24, pos_hint={'center_x': 0.5})
            reg_btn = Button(text='Crear cuenta', size_hint=(0.6, None), height=44, pos_hint={'center_x': 0.5},
                             background_normal='', background_color=(0.12, 0.6, 0.95, 1), color=(1,1,1,1), font_size=16)
            reg_back = Button(text='Volver', size_hint=(0.6, None), height=44, pos_hint={'center_x': 0.5},
                              background_normal='', background_color=(0.6,0.6,0.6,1), color=(1,1,1,1), font_size=16)
            reg_layout.add_widget(Label(text='Registro'))
            reg_layout.add_widget(reg_email)
            reg_layout.add_widget(reg_password)
            reg_layout.add_widget(reg_password_confirm)
            reg_layout.add_widget(reg_msg)
            reg_layout.add_widget(reg_btn)
            reg_layout.add_widget(reg_back)
            reg.clear_widgets()
            reg.add_widget(reg_layout)
            reg.ids = {'reg_email': reg_email, 'reg_password': reg_password, 'reg_password_confirm': reg_password_confirm, 'reg_msg': reg_msg}
            reg_btn.bind(on_press=lambda *_: reg.register())
            reg_back.bind(on_press=lambda *_: setattr(sm, 'current', 'login'))

            # Menu fallback
            menu = sm.get_screen('menu')
            menu_layout = BoxLayout(orientation='vertical', spacing=10, padding=12)
            # Botones más vistosos para Mesero y Chef
            btn_mesero = Button(text='Mesero', size_hint=(0.7, None), height=60, pos_hint={'center_x':0.5},
                                background_normal='', background_color=(0.12,0.6,0.95,1), color=(1,1,1,1), font_size=18)
            btn_chef = Button(text='Chef', size_hint=(0.7, None), height=60, pos_hint={'center_x':0.5},
                              background_normal='', background_color=(0.95,0.4,0.12,1), color=(1,1,1,1), font_size=18)
            btn_back_menu = Button(text='Volver', size_hint=(0.3, None), height=36, pos_hint={'center_x':0.5},
                                  background_normal='', background_color=(0.6,0.6,0.6,1), color=(1,1,1,1))
            menu_layout.add_widget(Label(text='Plato Listo'))
            menu_layout.add_widget(btn_mesero)
            menu_layout.add_widget(btn_chef)
            menu_layout.add_widget(btn_back_menu)
            # (El botón 'Ver Menú' se muestra ahora dentro de las opciones del Mesero)
            menu.clear_widgets()
            menu.add_widget(menu_layout)
            btn_mesero.bind(on_press=lambda *_: setattr(sm, 'current', 'mesero'))
            btn_chef.bind(on_press=lambda *_: setattr(sm, 'current', 'chef'))
            btn_back_menu.bind(on_press=lambda *_: setattr(sm, 'current', 'login'))
            

            # Mesero fallback
            mesero = sm.get_screen('mesero')
            mes_layout = BoxLayout(orientation='vertical', spacing=10, padding=12)
            mesa_input = TextInput(hint_text='Número de mesa', multiline=False, size_hint=(0.8, None), height=36, pos_hint={'center_x':0.5})
            pedido_input = TextInput(hint_text='Pedido', multiline=False, size_hint=(0.8, None), height=36, pos_hint={'center_x':0.5})
            mes_msg = Label(text='', size_hint=(0.8, None), height=28, pos_hint={'center_x':0.5})
            send_btn = Button(text='Enviar pedido', size_hint_y=None, height=48)
            mes_layout.add_widget(Label(text='Mesero - Toma de Pedido'))
            mes_layout.add_widget(mesa_input)
            mes_layout.add_widget(pedido_input)
            # Botón Ver Menú dentro de las opciones del Mesero
            btn_ver_menu = Button(text='Ver Menú', size_hint=(0.6, None), height=44, pos_hint={'center_x':0.5},
                                   background_normal='', background_color=(0.2,0.5,0.2,1), color=(1,1,1,1))
            mes_layout.add_widget(btn_ver_menu)
            mes_layout.add_widget(send_btn)
            mesero.clear_widgets()
            mesero.add_widget(mes_layout)
            mesero.ids = {'mesa_input': mesa_input, 'pedido_input': pedido_input, 'mes_msg': mes_msg}
            # añadir botón volver
            back_btn = Button(text='Volver', size_hint=(0.4, None), height=36, pos_hint={'center_x':0.5},
                              background_normal='', background_color=(0.6,0.6,0.6,1), color=(1,1,1,1))
            mes_layout.add_widget(mes_msg)
            mes_layout.add_widget(back_btn)
            back_btn.bind(on_press=lambda *_: setattr(sm, 'current', 'menu'))
            # enlazar Ver Menú del mesero a la pantalla de items
            btn_ver_menu.bind(on_press=lambda *_: setattr(sm, 'current', 'menu_items'))
            send_btn.bind(on_press=lambda *_: mesero.enviar_pedido())

            # Chef fallback
            chef = sm.get_screen('chef')
            chef_layout = BoxLayout(orientation='vertical', spacing=10, padding=12)
            pedidos_list = GridLayout(cols=1, size_hint_y=None)
            pedidos_list.bind(minimum_height=lambda instance, value: setattr(pedidos_list, 'height', value))
            chef_layout.add_widget(Label(text='Chef - Pedidos recibidos'))
            chef_layout.add_widget(pedidos_list)
            chef.clear_widgets()
            chef.add_widget(chef_layout)
            chef.ids = {'pedidos_layout': pedidos_list}
            # botón volver para chef
            chef_back = Button(text='Volver', size_hint=(0.4, None), height=36, pos_hint={'center_x':0.5},
                               background_normal='', background_color=(0.6,0.6,0.6,1), color=(1,1,1,1))
            chef_layout.add_widget(chef_back)
            chef_back.bind(on_press=lambda *_: setattr(sm, 'current', 'menu'))

            # Menu items fallback screen: lista de platos como botones
            menu_items = sm.get_screen('menu_items')
            items = ['Pizza Margarita', 'Hamburguesa', 'Ensalada César', 'Papas Fritas', 'Coca-Cola', 'Café']
            mi_layout = BoxLayout(orientation='vertical', spacing=8, padding=12)
            mi_layout.add_widget(Label(text='Menú'))
            from kivy.uix.scrollview import ScrollView
            scroll = ScrollView()
            grid = GridLayout(cols=1, spacing=8, size_hint_y=None)
            grid.bind(minimum_height=lambda inst, val: setattr(grid, 'height', val))
            from functools import partial
            for it in items:
                b = Button(text=it, size_hint_y=None, height=44, background_normal='', background_color=(0.9,0.9,0.9,0.9), color=(0,0,0,1))
                b.bind(on_press=partial(lambda btn, name: menu_items.view_item(name), name=it))
                grid.add_widget(b)
            scroll.add_widget(grid)
            mi_layout.add_widget(scroll)
            # botón volver en menu_items
            mi_back = Button(text='Volver', size_hint=(0.6, None), height=40, pos_hint={'center_x':0.5}, background_normal='', background_color=(0.6,0.6,0.6,1), color=(1,1,1,1))
            mi_layout.add_widget(mi_back)
            menu_items.clear_widgets()
            menu_items.add_widget(mi_layout)
            mi_back.bind(on_press=lambda *_: setattr(sm, 'current', 'menu'))

        # Intentar poner una imagen de fondo llamada 'estrella.jpg' (preferible en carpeta `assets/`)
        from kivy.uix.floatlayout import FloatLayout
        from kivy.uix.image import Image

        assets_candidate = os.path.join(os.path.dirname(__file__), 'assets', 'estrella.jpg')
        root_candidate = os.path.join(os.path.dirname(__file__), 'estrella.jpg')
        if os.path.exists(assets_candidate):
            img_path = assets_candidate
        elif os.path.exists(root_candidate):
            img_path = root_candidate
        else:
            img_path = None

        if img_path:
            root = FloatLayout()
            bg = Image(source=img_path, allow_stretch=True, keep_ratio=False, size_hint=(1, 1), pos=(0, 0))
            root.add_widget(bg)
            # Añadir el ScreenManager encima de la imagen
            sm.size_hint = (1, 1)
            root.add_widget(sm)
            return root
        else:
            return sm

    def record_event(self, name, details=None):
        """Registra una métrica simple escribiendo una línea JSON en `metrics.log`.

        name: nombre del evento (string)
        details: diccionario con detalles opcionales
        """
        entry = {
            'timestamp': datetime.datetime.utcnow().isoformat() + 'Z',
            'event': name,
        }
        if details is not None:
            entry['details'] = details

        try:
            # Usar logging estándar para escribir la línea JSON en el archivo
            msg = json.dumps(entry, ensure_ascii=False)
            if hasattr(self, 'metrics_logger'):
                self.metrics_logger.info(msg)
            else:
                # Fallback: escribir directamente si no hay logger
                path = os.path.join(os.path.dirname(__file__), 'metrics.log')
                with open(path, 'a', encoding='utf-8') as f:
                    f.write(msg + '\n')
        except Exception as e:
            # No interrumpir la app si falla el registro; imprimir para diagnóstico
            print('Error al registrar métrica:', e)

    def on_start(self):
        """Se ejecuta cuando la app arranca; guardamos timestamp de inicio y registramos evento."""
        try:
            # Guardamos inicio en dos formas: datetime para ISO y time.time() para cálculo directo si se desea
            self._start_time = datetime.datetime.utcnow()
            self._start_time_ts = time.time()
            self.record_event('Métrica 1: Inicio App', {'ts': self._start_time.isoformat() + 'Z'})
        except Exception as e:
            print('Error en on_start:', e)

    def on_stop(self):
        """Se ejecuta al cerrar la app; calcula duración y registra la métrica."""
        try:
            end_time = datetime.datetime.utcnow()
            start_time = getattr(self, '_start_time', None)
            # Preferir el cálculo preciso usando time.time() si está disponible
            duration_seconds = None
            if hasattr(self, '_start_time_ts'):
                duration_seconds = time.time() - self._start_time_ts
            elif start_time is not None:
                duration_seconds = (end_time - start_time).total_seconds()

            details = {
                'start_ts': start_time.isoformat() + 'Z' if start_time is not None else None,
                'end_ts': end_time.isoformat() + 'Z',
                'duration_seconds': duration_seconds,
            }
            self.record_event('Métrica 1: Duración Sesión', details)
        except Exception as e:
            print('Error en on_stop al registrar duración:', e)

    def start_guest_session(self):
        """Inicia una sesión como invitado: marca flag, registra métrica y navega al menú."""
        try:
            self.guest_session = True
            self.record_event('Métrica 1: Inicio Invitado')
            sm = None
            try:
                sm = App.get_running_app().root
            except Exception:
                sm = None
            # Si el root es un FloatLayout con ScreenManager, buscar el ScreenManager
            if sm is None:
                return
            # Si root es ScreenManager directamente
            if isinstance(sm, ScreenManager):
                sm.current = 'menu'
            else:
                # Buscar ScreenManager hijo
                for child in getattr(sm, 'children', []):
                    if isinstance(child, ScreenManager):
                        child.current = 'menu'
                        break
        except Exception as e:
            print('Error al iniciar sesión de invitado:', e)

if __name__ == '__main__':
    PlatoListoApp().run()
