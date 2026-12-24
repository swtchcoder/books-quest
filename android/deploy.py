#!/usr/bin/env python3
"""Run Qt's Android deployer with Books Quest's Buildozer settings.

Qt generates buildozer.spec during deployment. This wrapper patches that
generated file before Buildozer starts, then delegates the original CLI to
pyside6-android-deploy.
"""

from __future__ import annotations

import configparser
import runpy
from pathlib import Path


INCLUDE_EXTENSIONS = ("py", "png", "jpg", "json", "qss", "svg", "qml", "js")
APP_REQUIREMENTS = (
    "Pillow",
    "requests",
    # python-for-android does not pull requests' transitive dependencies
    # into the Qt Python bundle automatically.
    "urllib3",
    "idna",
    "certifi",
    "charset-normalizer",
    "dicts_paths_handler",
    "widgets_pagination_view",
)
EXCLUDED_DIRECTORIES = (
    ".git",
    "venv",
    "build",
    "dist",
    "deployment",
    "updater",
    "updater_old",
    "android",
)
EXCLUDED_PATTERNS = (
    "app/data/user_data/*",
    "app/data/app_data/installation_infos.json",
    "app/logs/*",
    "app/tmp/*",
)


def _items(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _patch_buildozer_spec(spec_path: Path) -> None:
    if not spec_path.is_file():
        return

    parser = configparser.ConfigParser(
        comment_prefixes=("#",), strict=False, allow_no_value=True
    )
    parser.read(spec_path, encoding="utf-8")

    extensions = _items(parser.get("app", "source.include_exts", fallback=""))
    for extension in INCLUDE_EXTENSIONS:
        if extension not in extensions:
            extensions.append(extension)
    parser.set("app", "source.include_exts", ",".join(extensions))

    requirements = _items(parser.get("app", "requirements", fallback=""))
    requirement_names = {item.split("==", 1)[0].lower() for item in requirements}
    for requirement in APP_REQUIREMENTS:
        if requirement.lower() not in requirement_names:
            requirements.append(requirement)
    parser.set("app", "requirements", ",".join(requirements))

    parser.set("app", "source.exclude_dirs", ",".join(EXCLUDED_DIRECTORIES))
    parser.set("app", "source.exclude_patterns", ",".join(EXCLUDED_PATTERNS))
    # Qt's bootstrap already installs the required SDK packages. Avoid
    # Buildozer trying to fetch an unavailable latest RC build-tools version.
    parser.set("app", "android.skip_update", "True")
    parser.set("buildozer", "log_level", "1")

    # The app uses private storage and the system image picker; it does not
    # need broad external-storage access. Keep one normalized network permission.
    permissions = [
        permission
        for permission in _items(
            parser.get("app", "android.permissions", fallback="")
        )
        if permission
        not in {
            "android.permission.WRITE_EXTERNAL_STORAGE",
            "WRITE_EXTERNAL_STORAGE",
            "INTERNET",
            "android.permission.INTERNET",
        }
    ]
    permissions.append("android.permission.INTERNET")
    parser.set("app", "android.permissions", ", ".join(permissions))

    with spec_path.open("w", encoding="utf-8") as spec_file:
        parser.write(spec_file)


def main() -> None:
    # android_deploy.py imports this same Buildozer class. Patch its
    # initialization hook, then execute Qt's original command-line entrypoint.
    from deploy_lib.android.buildozer import Buildozer

    original_initialize = Buildozer.initialize

    def initialize_and_patch(pysidedeploy_config) -> None:
        original_initialize(pysidedeploy_config=pysidedeploy_config)
        _patch_buildozer_spec(
            Path(pysidedeploy_config.project_dir) / "buildozer.spec"
        )

    Buildozer.initialize = staticmethod(initialize_and_patch)

    import android_deploy

    runpy.run_path(android_deploy.__file__, run_name="__main__")


if __name__ == "__main__":
    main()
