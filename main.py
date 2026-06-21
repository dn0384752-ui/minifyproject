import sys
import os

# Use absolute path to avoid import conflicts
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import MDTopAppBar BEFORE loading KV to register it with Kivy factory
from kivymd.uix.toolbar import MDTopAppBar

from kivy.lang import Builder
Builder.load_file(os.path.join(os.path.dirname(__file__), "minify.kv"))

import kivy
kivy.require("2.0.0")

from ui.app import MinifyApp

if __name__ == "__main__":
    MinifyApp().run()
