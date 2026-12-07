# ====== Code Summary ======
# Structure guard: every CI action is pinned by full commit SHA with its version in a comment, every
# base image by digest, and the values shared between the scripts and common stay equal.

# ====== Standard Library Imports ======
import re

# ====== Third-Party Library Imports ======
from support.worlds import TrackedFiles

USES = re.compile(r"^\s*(?:-\s*)?uses:\s*(\S+)(.*)$", re.M)
PINNED = re.compile(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}")
IMAGE_ARG = re.compile(r"^ARG \w+_IMAGE=(\S+)$", re.M)
FROM = re.compile(r"^FROM (\S+)", re.M)


def test_actions_are_pinned_by_sha():
    bad: list[str] = []
    for path in TrackedFiles.matching(".yaml"):
        if not path.startswith(".github/workflows/"):
            continue
        for action, comment in USES.findall(TrackedFiles.read(path)):
            if not PINNED.fullmatch(action) or not re.search(r"#\s*v\d", comment):
                bad.append(f"{path}: {action}")
    assert bad == [], f"pin by full SHA with '# vX.Y.Z': {bad}"


def test_images_are_pinned_by_digest():
    bad: list[str] = []
    for path in TrackedFiles.matching("Dockerfile"):
        text = TrackedFiles.read(path)
        stages = set(re.findall(r"^FROM \S+ AS (\w+)", text, re.M))
        bad += [f"{path}: {image}" for image in IMAGE_ARG.findall(text) if "@sha256:" not in image]
        for image in FROM.findall(text):
            if not (image.startswith("${") or image in stages or "@sha256:" in image):
                bad.append(f"{path}: {image}")
    assert bad == [], f"pin base images by digest: {bad}"


def test_marker_name_is_the_same_in_scripts_and_common():
    pattern = re.compile(r'MARKER_NAME: Final\[str\] = "([^"]+)"')
    common = pattern.findall(TrackedFiles.read("common/src/mcp_server_base/purge/task_purger.py"))
    scripts = pattern.findall(TrackedFiles.read("scripts/repo_tools/smoke_workspace.py"))
    assert common == scripts and len(common) == 1, "the purge marker name is written in both places"
