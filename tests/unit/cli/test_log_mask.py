from __future__ import annotations

import pytest

from dicehub.cli._log_mask import mask_secrets

M = "[redacted]"


@pytest.mark.parametrize(
    "line",
    [
        "Authorization: value",
        "export API_KEY=value",
        "AWS_SECRET_ACCESS_KEY value",
        "https://storage.test/a?X-Amz-Signature=value",
        "dhak_value",
        "+ curl value",
        "sh -c x + value",
        "id=session-value;",
    ],
)
def test_masks_the_complete_line(line: str) -> None:
    assert mask_secrets(f"Time = 1\n{line}\r\nEnd", "session-value") == f"Time = 1\n{M}\nEnd"


def test_masks_quoted_values_and_private_keys_over_several_lines() -> None:
    quoted = "a\n+ echo 'first\nsecond\nlast'\nb\n"
    assert mask_secrets(quoted) == f"a\n{M}\n{M}\n{M}\nb\n"
    # The key markers are split so that secret scanners do not report this file.
    key = "a\n-----BEGIN RSA PRIVATE " + "KEY-----\nit's\n-----END RSA PRIVATE " + "KEY-----\nb"
    assert mask_secrets(key) == f"a\n{M}\n{M}\n{M}\nb"


def test_keeps_ordinary_solver_output() -> None:
    text = "Time = 0.5\r\nsmoothSolver: Solving for Ux, residual = 1e+05\n\nEnd\n"
    assert mask_secrets(text) == text
    assert mask_secrets("") == ""
    assert mask_secrets("a\n", "") == "a\n"
