"""Offline regression tests for the bounded host inference-apply bridge."""
import io
import json
import unittest
from unittest.mock import patch

import host_inference_apply


class HostInferenceApplyTests(unittest.TestCase):
    def test_apply_captures_only_the_bounded_output_tail(self):
        def fake_run(*args, **kwargs):
            self.assertNotEqual(kwargs.get("stdout"), __import__("subprocess").PIPE)
            self.assertIs(kwargs.get("preexec_fn"), host_inference_apply._limit_child_output_file_size)
            output = kwargs["stdout"]
            output.write(b"x" * (host_inference_apply.MAX_OUTPUT + 17))
            output.write(b"TAIL")
            class Result:
                returncode = 7
            return Result()

        stdin = io.TextIOWrapper(io.BytesIO(b'{"action":"apply"}\n'))
        stdout = io.StringIO()
        with patch.object(host_inference_apply.sys, "stdin", stdin), \
             patch.object(host_inference_apply.sys, "stdout", stdout), \
             patch.object(host_inference_apply.subprocess, "run", side_effect=fake_run):
            self.assertEqual(host_inference_apply.main(), 0)

        response = json.loads(stdout.getvalue())
        self.assertFalse(response["success"])
        self.assertEqual(response["exit_code"], 7)
        self.assertEqual(len(response["output"]), host_inference_apply.MAX_OUTPUT)
        self.assertTrue(response["output"].endswith("TAIL"))

    def test_child_output_file_limit_is_applied(self):
        with patch.object(host_inference_apply.resource, "setrlimit") as setrlimit:
            host_inference_apply._limit_child_output_file_size()
        setrlimit.assert_called_once_with(
            host_inference_apply.resource.RLIMIT_FSIZE,
            (host_inference_apply.MAX_CAPTURE_FILE, host_inference_apply.MAX_CAPTURE_FILE),
        )

    def test_rejects_any_action_other_than_fixed_apply(self):
        stdin = io.TextIOWrapper(io.BytesIO(b'{"action":"shell","command":"id"}\n'))
        stdout = io.StringIO()
        with patch.object(host_inference_apply.sys, "stdin", stdin), \
             patch.object(host_inference_apply.sys, "stdout", stdout), \
             patch.object(host_inference_apply.subprocess, "run") as run:
            with self.assertRaisesRegex(ValueError, "Only the fixed inference apply action"):
                host_inference_apply.main()
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
