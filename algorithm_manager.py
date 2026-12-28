"""Small, deterministic algorithm plug-in host.

Plug-ins live below ``algorithms/`` and expose ``Algorithm`` with an optional
``reset(sim)`` and ``step(sim)`` method. They run in the simulation process so
all control commands remain on the fixed simulation clock.
"""
import importlib
import re


class AlgorithmManager:
    def __init__(self):
        self.name = "none"
        self.running = False
        self.error = ""
        self.plugin = None

    def load(self, name):
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_]{1,48}", name):
            raise ValueError("invalid algorithm name")
        module = importlib.import_module("algorithms." + name)
        plugin = getattr(module, "Algorithm", None)
        if plugin is None:
            raise ValueError("algorithm module must define Algorithm")
        self.plugin = plugin() if isinstance(plugin, type) else plugin
        self.name = name
        self.running = False
        self.error = ""

    def start(self, sim):
        if self.plugin is None:
            raise ValueError("load an algorithm first")
        reset = getattr(self.plugin, "reset", None)
        if reset:
            reset(sim)
        self.running = True

    def stop(self):
        self.running = False

    def step(self, sim):
        if not self.running or self.plugin is None:
            return
        try:
            self.plugin.step(sim)
        except Exception as exc:
            self.running = False
            self.error = f"{type(exc).__name__}: {exc}"

    def frame(self):
        return {"name": self.name, "running": self.running, "error": self.error}
