import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]
APP_DIR = ROOT / 'app'


def load_settings(**overrides):
    env = os.environ.copy()
    env.update(overrides)
    env['PYTHONPATH'] = os.pathsep.join((str(APP_DIR), str(ROOT)))
    return subprocess.run(
        [sys.executable, '-c', 'import settings'],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
    )


def test_production_requires_a_non_development_secret_key():
    result = load_settings(
        DEBUG='False',
        SECRET_KEY='dev-insecure-change-me-in-production',
        ALLOWED_HOSTS='localhost',
    )

    assert result.returncode != 0
    assert 'Set a unique SECRET_KEY' in result.stderr


def test_production_rejects_wildcard_allowed_hosts():
    result = load_settings(
        DEBUG='False',
        SECRET_KEY='test-secret',
        ALLOWED_HOSTS='*',
    )

    assert result.returncode != 0
    assert 'Set explicit ALLOWED_HOSTS' in result.stderr


def test_production_accepts_explicit_hosts_and_secret():
    result = load_settings(
        DEBUG='False',
        SECRET_KEY='test-secret',
        ALLOWED_HOSTS='preview.example.test',
    )

    assert result.returncode == 0, result.stderr
