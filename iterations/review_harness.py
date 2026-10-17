"""Drive a game UI version through its screens and save screenshots.

Usage: python review_harness.py <module.py> <out_dir>
The module must define App and an optional DEMO list of (label, fn(app)) steps.
"""
import ctypes
import importlib.util
import os
import sys

from PIL import ImageGrab

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass


def main(path, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    spec = importlib.util.spec_from_file_location("game_ui", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    app = mod.App()
    app.attributes("-topmost", True)
    steps = list(getattr(mod, "DEMO", []))

    def run(i=0):
        if i >= len(steps):
            app.destroy()
            return
        label, fn = steps[i]
        try:
            fn(app)
        except Exception as e:
            print(f"step {label} FAILED: {e!r}")
        app.update()

        def shoot():
            app.update()
            x, y = app.winfo_rootx(), app.winfo_rooty()
            w, h = app.winfo_width(), app.winfo_height()
            ImageGrab.grab((x, y, x + w, y + h), all_screens=True).save(
                os.path.join(out_dir, f"{i:02d}_{label}.png"))
            print("shot", label)
            run(i + 1)

        app.after(getattr(mod, "DEMO_DELAY", 400), shoot)

    app.after(600, run)
    app.mainloop()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
