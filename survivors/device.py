"""Platform specifics: Android detection, writable storage, haptics."""
import os

IS_ANDROID = "ANDROID_ARGUMENT" in os.environ or "ANDROID_PRIVATE" in os.environ


def save_dir():
    if os.environ.get("SURVIVORS_SAVE"):  # used by the benchmark / screenshot tooling
        base = os.environ["SURVIVORS_SAVE"]
    elif IS_ANDROID:
        base = os.environ.get("ANDROID_PRIVATE") or os.getcwd()
    else:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(base, "save")
    os.makedirs(path, exist_ok=True)
    return path


_vibrator = None


def vibrate(ms):
    """Short haptic pulse on Android; no-op elsewhere."""
    global _vibrator
    if not IS_ANDROID:
        return
    try:
        if _vibrator is None:
            from jnius import autoclass  # available inside python-for-android builds
            act = autoclass("org.kivy.android.PythonActivity").mActivity
            ctx = autoclass("android.content.Context")
            _vibrator = act.getSystemService(ctx.VIBRATOR_SERVICE)
        _vibrator.vibrate(int(ms))
    except Exception:
        _vibrator = False
