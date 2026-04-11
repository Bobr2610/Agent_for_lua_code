import os
import tempfile
import unittest
from pathlib import Path

from agent.components.retriever import Retriever


class TestRetrieverFileFirst(unittest.TestCase):
    def setUp(self) -> None:
        self._old_env = os.environ.copy()

    def tearDown(self) -> None:
        os.environ.clear()
        os.environ.update(self._old_env)

    def test_file_first_indexing_prefers_matching_chunk(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            (root / "alpha.lua").write_text("function hello()\n  return wf.vars.emails[#wf.vars.emails]\nend\n", encoding="utf-8")
            (root / "beta.lua").write_text("function now()\n  return os.time()\nend\n", encoding="utf-8")

            os.environ["RETRIEVER_TEMPLATES_DIR"] = str(root / "templates_missing")
            os.environ["RETRIEVER_INDEX_ROOT"] = str(root)
            os.environ["RETRIEVER_INDEX_EXTENSIONS"] = ".lua"
            os.environ["RETRIEVER_USE_SPACY"] = "false"
            os.environ["RETRIEVER_USE_EMBEDDINGS"] = "false"
            os.environ["RETRIEVER_USE_RERANKER"] = "false"
            os.environ["RETRIEVER_ENABLE_QDRANT"] = "false"

            retriever = Retriever()
            scored = retriever.top_k_with_scores("получи последний email", k=20)

            self.assertTrue(scored)
            names = [item["name"] for item in scored]
            texts = "\n".join(item["text"] for item in scored)
            self.assertTrue(any("alpha.lua" in name for name in names))
            self.assertIn("wf.vars.emails[#wf.vars.emails]", texts)

    def test_runtime_config_errors_for_missing_embedding_model(self) -> None:
        os.environ["RETRIEVER_USE_EMBEDDINGS"] = "true"
        os.environ["RETRIEVER_EMBEDDING_MODEL"] = ""
        os.environ["RETRIEVER_USE_RERANKER"] = "false"
        os.environ["RETRIEVER_ENABLE_QDRANT"] = "false"

        retriever = Retriever()
        errors = retriever.get_runtime_config_errors()

        self.assertTrue(any("RETRIEVER_EMBEDDING_MODEL" in item for item in errors))


if __name__ == "__main__":
    unittest.main()
