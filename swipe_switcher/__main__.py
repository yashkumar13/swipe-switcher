import sys

if len(sys.argv) > 1 and sys.argv[1] not in ("--tray", "--minimized"):
    from .main import main  # terminal mode: --cli, --show, --debug, --dry-run...
else:
    from .gui import main   # the app
main()
