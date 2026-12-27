"""Run Foundation checks on a freshly created, isolated Compose project."""

import os
import secrets
import subprocess

from init_env import ROOT, generate


def main():
    project = "vk-test-" + secrets.token_hex(8)
    env = {**os.environ, **generate(), "COMPOSE_PROJECT_NAME": project}
    command = ["docker", "compose", "--env-file", ".env.example", "-p", project]

    def compose(*args):
        subprocess.run([*command, *args], cwd=ROOT, env=env, check=True)

    def run(service, *args):
        compose("run", "--rm", "-T", "--no-deps", "-e", "VK_TEST=1", service, *args)

    try:
        compose("build", "staff")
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
    finally:
        # Only the randomly named project above owns these disposable volumes.
        compose("down", "--volumes", "--remove-orphans", "--rmi", "local")


if __name__ == "__main__":
    main()
