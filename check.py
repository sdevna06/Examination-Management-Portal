import os
import sys

try:
    import checksumdir
except ModuleNotFoundError:
    print("Missing dependency: install it with 'pip install checksumdir setuptools' and rerun this script.")
    sys.exit(1)

root = os.path.abspath(os.path.dirname(__file__))
hash = checksumdir.dirhash(root)
print("Directory Checksum:", hash)