"""Share installed media dependencies, never another account's source data."""
from pathlib import Path


def media_python(directory):
    root=Path(directory)
    candidates=[root/'VideoTools/bin/python3']
    # Account data lives at DATA_ROOT/accounts/<stable-id>/ui. The original
    # installation keeps only executable dependencies/models at DATA_ROOT/ui.
    if root.name=='ui' and root.parent.parent.name=='accounts':
        candidates.append(root.parents[2]/'ui/VideoTools/bin/python3')
    return next((path for path in candidates if path.is_file()),None)
