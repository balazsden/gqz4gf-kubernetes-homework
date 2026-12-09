"""Prepare the Python 1.0 source for the initial Docker image."""
import pathlib
import sys

path = pathlib.Path(sys.argv[1])
text = path.read_text(encoding="utf-8")
text = text.replace('VERSION = "2.0"', 'VERSION = "1.0"')
text = text.replace('MESSAGE = "Hello from Python 2.0! Rolling update successful."',
                    'MESSAGE = "Hello from Python!"')
path.write_text(text, encoding="utf-8")
