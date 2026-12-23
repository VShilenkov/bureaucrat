from pathlib import Path


MANIFEST_SUFFIX = ".manifest.yaml"
INCLUDE_SUFFIX = ".include.yaml"
DEFAULT_MANIFEST_NAME = "manifest.yaml"


def is_manifest_file(path):
    name = Path(path).name.lower()
    return name == DEFAULT_MANIFEST_NAME or name.endswith(MANIFEST_SUFFIX)


def is_include_file(path):
    return Path(path).name.lower().endswith(INCLUDE_SUFFIX)
