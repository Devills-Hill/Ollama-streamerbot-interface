"""Tests for update status and verified pre-update checkpoints."""
import tempfile
import unittest
from pathlib import Path

from update_manager import create_pre_update_checkpoint, read_release_notes, update_status


class UpdateManagerTests(unittest.TestCase):
    def test_update_status_is_read_only_and_reports_release_source_boundary(self):
        with tempfile.TemporaryDirectory() as directory:
            status = update_status(Path(directory))
            self.assertFalse(status["automatic_deployment"])
            self.assertFalse(status["github_actions_used"])
            self.assertEqual(status["release_check"], "not_configured")

    def test_pre_update_checkpoint_is_created_and_verified(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "settings.json").write_text('{"temperature":0.7}', encoding="utf-8")
            backup = create_pre_update_checkpoint(root)
            self.assertTrue((root / "backups" / backup["filename"]).is_file())
            self.assertGreater(backup["file_count"], 0)


    def test_release_notes_are_read_and_bounded(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "CHANGELOG.md"
            path.write_text("# Release notes\\nCompatibility: additive migrations.\\n", encoding="utf-8")
            notes = read_release_notes(path)
            self.assertIn("Compatibility: additive migrations.", notes)
            self.assertLessEqual(len(notes), 12000)

    def test_deployment_requires_candidate_changelog_before_update(self):
        repository = Path(__file__).resolve().parents[1]
        script = (repository / "docker-deploy.sh").read_text(encoding="utf-8")
        self.assertIn("git cat-file -e FETCH_HEAD:CHANGELOG.md", script)
        self.assertIn("git show FETCH_HEAD:CHANGELOG.md", script)


    def test_deployment_script_detects_and_recovers_interrupted_updates(self):
        repository = Path(__file__).resolve().parents[1]
        script = (repository / "docker-deploy.sh").read_text(encoding="utf-8")
        ignore = (repository / ".gitignore").read_text(encoding="utf-8")
        self.assertIn('if [[ "${1:-}" == "--recover" ]]', script)
        self.assertIn("interrupted or invalid deployment state was detected", script)
        self.assertIn("write_deploy_state deploying", script)
        self.assertIn("write_deploy_state rolled_back", script)
        self.assertIn("write_deploy_state healthy", script)
        self.assertIn('[[ "$(git branch --show-current)" == "main" ]]', script)
        self.assertIn("docker compose up -d --no-deps --no-build backend", script)
        self.assertIn("wait_for_backend_health", script)
        self.assertNotIn("docker compose down", script)
        self.assertNotIn("docker volume rm", script)
        self.assertIn(".nr5-deploy-state", ignore)


    def test_deployment_script_stages_backend_and_keeps_inference_and_volumes_untouched(self):
        repository = Path(__file__).resolve().parents[1]
        script = (repository / "docker-deploy.sh").read_text(encoding="utf-8")
        compose = (repository / "docker-compose.yml").read_text(encoding="utf-8")

        self.assertIn("docker image tag", script)
        self.assertIn("docker compose build --pull backend", script)
        self.assertIn("create_pre_update_checkpoint", script)
        self.assertIn('docker compose run --rm --no-deps -T backend python -c', script)
        self.assertNotIn('docker compose exec -T backend python -c', script)
        self.assertIn("--no-deps --no-build backend", script)
        self.assertIn("rollback_backend", script)
        self.assertIn("ollama-streamerbot-interface-backend:${APP_IMAGE_TAG:-current}", compose)
        self.assertNotIn("docker compose down", script)
        self.assertNotIn("docker compose pull llama", script)
        self.assertNotIn("docker rm", script)
        self.assertNotIn("docker volume rm", script)


if __name__ == "__main__":
    unittest.main()
