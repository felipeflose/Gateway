"""A esteira mora no repo sdlc (github.com/felipeflose/sdlc). Este nome fica para quem já usa o daqui."""
import sys

if __name__ == "__main__":       # python -m gateway.sdlc_metricas
    import runpy
    runpy.run_module("sdlc.sdlc_metricas", run_name="__main__", alter_sys=True)
else:
    from sdlc import sdlc_metricas as _m
    sys.modules[__name__] = _m
