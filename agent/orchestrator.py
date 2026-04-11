import json
import logging
import time

from agent.components.clarification_manager import ClarificationManager
from agent.components.code_generator import CodeGenerator
from agent.components.intent_analyzer import IntentAndAmbiguityAnalyzer
from agent.components.lowcode_contract import LowCodeContract
from agent.components.prompt_builder import PromptBuilder
from agent.components.refinement_engine import RefinementEngine
from agent.components.request_normalizer import RequestNormalizer
from agent.components.response_formatter import ResponseFormatter
from agent.components.retriever import Retriever
from agent.components.validation_orchestrator import ValidationOrchestrator
from agent.config import settings
from agent.session_store import SessionStore


logger = logging.getLogger(__name__)


class AgentOrchestrator:
    def __init__(self) -> None:
        self.sessions = SessionStore()
        self.normalizer = RequestNormalizer()
        self.intent = IntentAndAmbiguityAnalyzer()
        self.lowcode_contract = LowCodeContract()
        self.clarification = ClarificationManager()
        self.retriever = Retriever()
        self.prompt_builder = PromptBuilder()
        self.generator = CodeGenerator()
        self.validator = ValidationOrchestrator()
        self.refiner = RefinementEngine(self.generator, self.prompt_builder)
        self.response_formatter = ResponseFormatter()

    def run(self, prompt: str, session_id: str | None, clarification_answers: dict[str, str]) -> dict:
        started_at = time.perf_counter()
        sid, session = self.sessions.get_or_create(session_id)

        clean_prompt = self.normalizer.normalize(prompt)
        language = self.normalizer.detect_language(clean_prompt)
        session.prompt_history.append(clean_prompt)
        self.clarification.apply_answers(session, clarification_answers)

        intent = self.intent.analyze(clean_prompt)
        if intent["need_clarification"] and not session.answers:
            self.clarification.save_questions(session, intent["questions"])
            return self.response_formatter.format(
                session_id=sid,
                code="",
                status="need_clarification",
                questions=intent["questions"],
                errors=[],
                iterations=0,
                latency_ms=self._latency_ms(started_at),
                refine_stop_reason="need_clarification",
                retrieval_top_scores=[],
            )

        retrieval_items = self.retriever.top_k_with_scores(clean_prompt, settings.top_k_examples)
        retriever_config_errors = self.retriever.get_runtime_config_errors()
        agent_config_errors = settings.get_runtime_config_errors()
        runtime_config_errors = agent_config_errors + retriever_config_errors
        examples = [item["text"] for item in retrieval_items]
        retrieval_top_scores = [
            {"name": item.get("name", ""), "score": item.get("score", 0.0)}
            for item in retrieval_items
        ]
        gen_prompt = self.prompt_builder.build_generation_prompt(
            user_prompt=clean_prompt,
            language=language,
            examples=examples,
            answers=session.answers,
        )
        generation_result = self.generator.generate_with_meta(gen_prompt)
        raw_response = generation_result.get("text", "")
        generation_source = generation_result.get("source", "model")
        generation_attempts = int(generation_result.get("attempts", 1) or 1)
        generation_error = generation_result.get("error", "")
        code, key_name = self.lowcode_contract.extract_lua_code(raw_response)

        best_code = code
        iterations = 0
        syntax_ok, static_ok, errors = self.validator.validate_full(best_code)
        seen_states: dict[tuple[str, tuple[str, ...]], int] = {}
        same_code_streak = 0
        refine_stop_reason = "syntax_ok" if syntax_ok else "max_refine_steps"

        while not syntax_ok and iterations < settings.max_refine_steps:
            state_key = (best_code.strip(), tuple(sorted(errors)))
            seen_states[state_key] = seen_states.get(state_key, 0) + 1
            if seen_states[state_key] > settings.refine_repeat_state_limit:
                guard_msg = "Refine guard triggered: repeated validation state."
                if guard_msg not in errors:
                    errors.append(guard_msg)
                refine_stop_reason = "guard_repeat_state"
                break

            iterations += 1
            refined_raw = self.refiner.refine(best_code, errors)
            refined_code, refined_key_name = self.lowcode_contract.extract_lua_code(refined_raw)
            if refined_code.strip() == best_code.strip():
                same_code_streak += 1
            else:
                same_code_streak = 0

            best_code = refined_code
            if refined_key_name:
                key_name = refined_key_name
            syntax_ok, static_ok, errors = self.validator.validate_full(best_code)

            if not syntax_ok and same_code_streak >= settings.refine_same_code_limit:
                guard_msg = "Refine guard triggered: model returned unchanged code repeatedly."
                if guard_msg not in errors:
                    errors.append(guard_msg)
                refine_stop_reason = "guard_same_code"
                break

        if syntax_ok:
            refine_stop_reason = "syntax_ok"
        elif iterations >= settings.max_refine_steps and refine_stop_reason == "max_refine_steps":
            refine_stop_reason = "max_refine_steps"

        status = "ok" if syntax_ok else ("partial" if best_code else "error")
        final_payload = self.lowcode_contract.build_lowcode_json_string(best_code, key_name)
        response = self.response_formatter.format(
            session_id=sid,
            code=final_payload,
            status=status,
            questions=[],
            errors=errors,
            iterations=iterations,
            syntax_ok=syntax_ok,
            static_ok=static_ok,
            generation_source=generation_source,
            generation_attempts=generation_attempts,
            generation_error=generation_error,
            latency_ms=self._latency_ms(started_at),
            refine_stop_reason=refine_stop_reason,
            retrieval_top_scores=retrieval_top_scores,
            retriever_config_errors=retriever_config_errors,
            runtime_config_errors=runtime_config_errors,
        )
        self._log_eval_report(response)
        return response

    @staticmethod
    def _latency_ms(started_at: float) -> int:
        return int((time.perf_counter() - started_at) * 1000)

    def _log_eval_report(self, response: dict) -> None:
        runtime = response.get("runtime", {})
        generation = response.get("generation", {})
        report = {
            "session_id": response.get("session_id", ""),
            "status": response.get("status", ""),
            "iterations": response.get("iterations", 0),
            "latency_ms": runtime.get("latency_ms", 0),
            "refine_stop_reason": runtime.get("refine_stop_reason", "none"),
            "retrieval_top_scores": runtime.get("retrieval_top_scores", []),
            "generation_source": generation.get("source", "model"),
            "generation_attempts": generation.get("attempts", 1),
            "used_fallback": generation.get("used_fallback", False),
            "error_count": len(response.get("errors", [])),
        }
        logger.info("eval_report=%s", json.dumps(report, ensure_ascii=False))
