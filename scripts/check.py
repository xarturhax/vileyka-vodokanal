"""Run portal, document and search checks on a freshly created, isolated Compose project."""

import os
import secrets
import subprocess
import sys

from init_env import ROOT, generate


def main():
    project = "vk-test-" + secrets.token_hex(8)
    env = {**os.environ, **generate(), "COMPOSE_PROJECT_NAME": project}
    command = ["docker", "compose", "--env-file", ".env.example", "-p", project]

    def compose(*args):
        subprocess.run([*command, *args], cwd=ROOT, env=env, check=True)

    def run(service, *args):
        compose(
            "run",
            "--rm",
            "-T",
            "--no-deps",
            "-e",
            "VK_TEST=1",
            "-e",
            "SEARCH_MODEL_DIR=/disabled",
            service,
            *args,
        )

    try:
        compose("build", "db", "staff")
        run("staff", "ruff", "check", ".")
        run("staff", "ruff", "format", "--check", ".")
        compose("up", "--wait", "db")
        for profile in ("staff", "public"):
            owner = f"migrate-{profile}"
            run(owner)
            run(owner)
            run(owner, "python", "manage.py", "makemigrations", "--check", "--dry-run")
            run(owner, "python", "-m", "tests.prepare")
            run(profile, "python", "manage.py", "check")
            run(profile, "python", "manage.py", "migrate", "--check")
            run(profile, "python", "-m", "unittest", "-v", "tests.portals")
        for service, suite in (("staff", "Upload"), ("worker", "Worker"), ("staff", "Preview")):
            run(service, "python", "-m", "unittest", "-v", f"tests.documents.{suite}")
        for service, suite in (("staff", "Fixtures"), ("worker", "Index"), ("staff", "Search")):
            run(service, "python", "-m", "unittest", "-v", f"tests.search.{suite}")
        if "--with-model" in sys.argv:
            compose(
                "run",
                "--rm",
                "-T",
                "--no-deps",
                "-e",
                "VK_TEST=1",
                "worker",
                "python",
                "-m",
                "unittest",
                "-v",
                "tests.search.LocalModel",
            )
    finally:
        # Only the randomly named project above owns these disposable volumes.
        compose("down", "--volumes", "--remove-orphans", "--rmi", "local")


if __name__ == "__main__":
    main()
