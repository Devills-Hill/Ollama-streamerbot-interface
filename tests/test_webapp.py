_TEMP = tempfile.TemporaryDirectory(prefix="nr5-web-tests-")
os.environ["APP_DATA_DIR"] = _TEMP.name
os.environ["WEB_UI_TOKEN"] = "test-token-that-is-long-enough-123456"
os.environ["WEB_AUTH_MODE"] = "token"
import webapp


class DockerImagePackagingTests(unittest.TestCase):
    def test_dockerfile_copies_every_new_runtime_module(self):
        dockerfile = (Path(__file__).resolve().parents[1] / "Dockerfile").read_text(encoding="utf-8")
        copy_lines = [line for line in dockerfile.splitlines() if line.startswith("COPY ") and line.endswith(" /app/")]
        copied = " ".join(copy_lines)
        for module in ("backup_manager.py", "character_guide.py", "character_continuity.py"):
            with self.subTest(module=module):
                self.assertIn(module, copied)


class WaitressWSGIAdapterTests(unittest.TestCase):
    @staticmethod
    def _request(path, method="GET", headers=None, body=b""):
        from io import BytesIO