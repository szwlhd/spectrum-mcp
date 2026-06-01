"""Unit tests for Docker packaging — T009.

Tests written FIRST (TDD Red phase). They FAIL until Dockerfile is created (T010).
"""
from __future__ import annotations

import os
import re

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DOCKERFILE_PATH = os.path.join(REPO_ROOT, "Dockerfile")


class TestDockerfile:

    def test_dockerfile_exists(self):
        """Dockerfile must exist at repository root."""
        assert os.path.isfile(DOCKERFILE_PATH), (
            f"Dockerfile not found at {DOCKERFILE_PATH}. Create it as part of T010."
        )

    def test_dockerfile_has_no_hardcoded_secrets(self):
        """Dockerfile must not contain hardcoded secrets/credentials."""
        if not os.path.isfile(DOCKERFILE_PATH):
            pytest.skip("Dockerfile does not exist yet")
        content = open(DOCKERFILE_PATH).read()
        # Check for patterns that look like hardcoded values (not variable references)
        forbidden = [
            r'PASSWORD\s*=\s*["\']?\w+["\']',
            r'SECRET\s*=\s*["\']?\w+["\']',
            r'API_KEY\s*=\s*["\']?\w+["\']',
            r'TOKEN\s*=\s*["\']?\w+["\']',
        ]
        for pattern in forbidden:
            match = re.search(pattern, content, re.IGNORECASE)
            assert match is None, (
                f"Dockerfile appears to contain hardcoded secret (pattern: {pattern}). "
                "All secrets must be supplied at runtime via environment variables."
            )

    def test_dockerfile_uses_non_root_user(self):
        """Dockerfile must switch to a non-root user."""
        if not os.path.isfile(DOCKERFILE_PATH):
            pytest.skip("Dockerfile does not exist yet")
        content = open(DOCKERFILE_PATH).read()
        assert "USER spectrum" in content, (
            "Dockerfile must switch to non-root user 'spectrum' before CMD."
        )

    def test_dockerfile_exposes_port(self):
        """Dockerfile must expose port 8000."""
        if not os.path.isfile(DOCKERFILE_PATH):
            pytest.skip("Dockerfile does not exist yet")
        content = open(DOCKERFILE_PATH).read()
        assert "EXPOSE 8000" in content, "Dockerfile must EXPOSE 8000."

    def test_env_example_exists(self):
        """'.env.example' must exist to document required environment variables."""
        env_example = os.path.join(REPO_ROOT, ".env.example")
        assert os.path.isfile(env_example), (
            f".env.example not found at {env_example}. Create it as part of T012."
        )

