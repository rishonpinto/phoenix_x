import importlib
import sys

print("Python version:", sys.version.split()[0])
missing = []
for module, package in [("numpy", "numpy"), ("flask", "flask")]:
    try:
        importlib.import_module(module)
        print(f"OK       {package}")
    except ImportError:
        print(f"MISSING  {package}")
        missing.append(package)

if missing:
    print("\nInstall the missing packages with:")
    print("    python -m pip install " + " ".join(missing))
else:
    print("\nAll packages are installed. Next run: python demo.py  or  python app.py")
