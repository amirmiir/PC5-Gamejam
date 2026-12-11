import os

# Run pygame without a window during tests.
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")  # the mixer works, but nothing reaches the speakers
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
