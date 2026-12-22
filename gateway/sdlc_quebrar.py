"""A esteira mora no repo sdlc (github.com/felipeflose/sdlc). Este nome fica para quem já usa o daqui."""
import sys

if __name__ == "__main__":       # python -m gateway.sdlc_quebrar
    import runpy
    runpy.run_module("sdlc.sdlc_quebrar", run_name="__main__", alter_sys=True)
else:
    from sdlc import sdlc_quebrar as _m
    sys.modules[__name__] = _m
