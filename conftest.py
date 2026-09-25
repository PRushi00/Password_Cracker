import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

# Tests run from a local checkout, not from an activated removable-media
# deployment, so bypass the deployment guard for the whole test session.
os.environ.setdefault("AUTHTESTER_ALLOW_ANY", "1")
