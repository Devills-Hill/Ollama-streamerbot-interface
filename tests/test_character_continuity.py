"""Tests for the owner-controlled persistent curiosity layer."""
import json
import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from character_continuity import (
    validate_curiosity_store, load_curiosity_context, read_curiosity_store_file,
)

class CuriosityContinuityTests(unittest.TestCase):
    def setUp(self):
        self.store={"interests":[{"id":"space","topic":"deep space","notes":"The owner wants to revisit discoveries about exoplanets.","keywords":["exoplanet","astronomy","planet","telescope"],"active":True}]}
    def test_relevant_interest_is_recalled_from_persistent_json(self):
        context=load_curiosity_context(json.dumps(self.store),"I saw a new exoplanet through a telescope")
        self.assertIn("deep space",context)
        self.assertIn("Never claim",context)
        self.assertIn("deep space", load_curiosity_context(self.store, "I saw a new exoplanet through a telescope"))
    def test_unrelated_message_does_not_recall_interest(self):
        self.assertEqual(load_curiosity_context(json.dumps(self.store),"Good morning"),"")
    def test_topic_and_keywords_match_whole_words_not_substrings(self):
        store={"interests":[{"id":"art","topic":"art","notes":"The owner enjoys visual art.","keywords":["art","painting"],"active":True}]}
        self.assertEqual(load_curiosity_context(json.dumps(store),"The party was lively"),"")
        self.assertIn("visual art",load_curiosity_context(json.dumps(store),"I visited an art gallery"))
    def test_keyword_phrases_match_as_contiguous_words(self):
        store={"interests":[{"id":"machine-learning","topic":"machine learning","notes":"The owner follows machine learning.","keywords":["neural network","model training"],"active":True}]}
        context=load_curiosity_context(json.dumps(store),"I read about a neural network and model training")
        self.assertIn("machine learning",context)
    def test_inactive_card_and_invalid_store_fail_closed(self):
        self.store["interests"][0]["active"]=False
        self.assertEqual(load_curiosity_context(json.dumps(self.store),"exoplanet astronomy"),"")
        self.assertEqual(load_curiosity_context("{broken","exoplanet astronomy"),"")
    def test_file_reader_defaults_when_missing_and_rejects_oversized_content(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "character_continuity.json"
            self.assertEqual(read_curiosity_store_file(path), {"interests": []})
            path.write_text(" " * (64 * 1024 + 1), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "maximum supported file size"):
                read_curiosity_store_file(path)

    def test_file_reader_rejects_symlinks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "outside.json"
            target.write_text('{"interests":[]}', encoding="utf-8")
            link = root / "character_continuity.json"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("File symlinks are unavailable on this platform.")
            with self.assertRaisesRegex(ValueError, "non-symlink"):
                read_curiosity_store_file(link)

    def test_file_reader_open_is_nonblocking_and_rejects_fifo_replacement(self):
        if not hasattr(os, "mkfifo"):
            self.skipTest("FIFOs are unavailable on this platform.")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "character_continuity.json"
            path.write_text('{"interests":[]}', encoding="utf-8")
            real_open = os.open
            observed = {}

            def replace_with_fifo(target, flags, *args, **kwargs):
                if Path(target) == path:
                    path.unlink()
                    os.mkfifo(path)
                    observed["flags"] = flags
                return real_open(target, flags, *args, **kwargs)

            with patch("character_continuity.os.open", side_effect=replace_with_fifo):
                with self.assertRaisesRegex(ValueError, "regular"):
                    read_curiosity_store_file(path)
            self.assertTrue(observed["flags"] & getattr(os, "O_NONBLOCK", 0))
            self.assertTrue(observed["flags"] & getattr(os, "O_NOFOLLOW", 0))

    def test_bounded_schema_and_private_data_validation(self):
        with self.assertRaises(ValueError):
            validate_curiosity_store(json.dumps({"interests":[{"id":"x","topic":"x","notes":"password secret","keywords":["x"],"active":True}]}))
        with self.assertRaises(ValueError):
            validate_curiosity_store(json.dumps({"interests":[{}]*21}))
if __name__=="__main__": unittest.main()
