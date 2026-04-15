import json
import logging
import time
from collections.abc import Iterator
from pathlib import Path

from agent.core.clarification_manager import ClarificationManager
from agent.core.context_compactor import ContextCompactor
from agent.core.code_generator import CodeGenerator
from agent.core.intent_analyzer import IntentAndAmbiguityAnalyzer
from agent.core.lowcode_contract import LowCodeContract
from agent.core.permission_manager import PermissionManager
from agent.core.prompt_builder import PromptBuilder
from agent.core.refinement_engine import RefinementEngine
from agent.core.request_normalizer import RequestNormalizer
from agent.core.response_formatter import ResponseFormatter
from agent.core.retriever import Retriever
from agent.core.subagent_layer import SubagentLayer
from agent.core.validation_orchestrator import ValidationOrchestrator
from agent.core.config import settings
from agent.core.session_store import SessionStore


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
        self.permission = PermissionManager()
        self.compactor = ContextCompactor(
            max_chars=settings.context_compact_max_chars,
            keep_recent=settings.context_compact_keep_recent,
        )
        self.subagents = SubagentLayer(
            retriever=self.retriever,
            prompt_builder=self.prompt_builder,
            generator=self.generator,
            validator=self.validator,
            contract=self.lowcode_contract,
        )
        self._template_names_cache: set[str] | None = None

    def run(
        self,
        prompt: str,
        session_id: str | None,
        clarification_answers: dict[str, str],
        permission_replies: dict[str, str] | None = None,
    ) -> dict:
        final_response: dict | None = None
        for event in self.run_stream(
            prompt=prompt,
            session_id=session_id,
            clarification_answers=clarification_answers,
            permission_replies=permission_replies or {},
        ):
            if event.get("type") == "response.final":
                final_response = event.get("payload", {})
        return final_response or {}

    def run_stream(
        self,
        *,
        prompt: str,
        session_id: str | None,
        clarification_answers: dict[str, str],
        permission_replies: dict[str, str],
    ) -> Iterator[dict]:
        started_at = time.perf_counter()
        sid, session = self.sessions.get_or_create(session_id)
        session.pending_permissions = []

        yield self._event("session.status", sid, {"status": "busy"})
        yield self._event("phase.started", sid, {"phase": "normalize"})

        clean_prompt = self.normalizer.normalize(prompt)
        language = self.normalizer.detect_language(clean_prompt)
        session.prompt_history.append(clean_prompt)
        self.clarification.apply_answers(session, clarification_answers)
        yield self._event("phase.completed", sid, {"phase": "normalize", "language": language})

        compact_permission = self._check_permission(
            sid=sid,
            role="orchestrator",
            action="session.compact",
            permission_replies=permission_replies,
            session=session,
        )
        if compact_permission == "deny":
            yield self._event("permission.replied", sid, {"action": "session.compact", "decision": "deny"})
        elif compact_permission == "ask":
            yield self._event("permission.asked", sid, {"action": "session.compact", "role": "orchestrator"})
        else:
            compact_result = self.compactor.maybe_compact(session)
            if compact_result.get("compacted"):
                yield self._event(
                    "context.compacted",
                    sid,
                    {
                        "dropped": compact_result.get("dropped", 0),
                        "compaction_count": session.compaction_count,
                    },
                )

        logger.info("[CLARIFY] Analyzing intent...")
        intent = self.intent.analyze(clean_prompt)
        if intent["need_clarification"] and not session.answers:
            logger.info(f"[CLARIFY] Questions required: {len(intent['questions'])}")
            self.clarification.save_questions(session, intent["questions"])
            response = self.response_formatter.format(
                session_id=sid,
                code="",
                status="need_clarification",
                questions=intent["questions"],
                permission_requests=list(session.pending_permissions),
                errors=[],
                iterations=0,
                latency_ms=self._latency_ms(started_at),
                refine_stop_reason="need_clarification",
                retrieval_top_scores=[],
            )
            yield self._event("response.final", sid, response)
            yield self._event("session.status", sid, {"status": "idle"})
            return

        permission_state = self._check_permission(
            sid=sid,
            role="explorer",
            action="task.explore",
            permission_replies=permission_replies,
            session=session,
        )
        if permission_state == "deny":
            response = self._permission_blocked_response(
                session_id=sid,
                started_at=started_at,
                reason="task.explore denied by permission policy",
                pending=session.pending_permissions,
            )
            yield self._event("response.final", sid, response)
            yield self._event("session.status", sid, {"status": "idle"})
            return
        if permission_state == "ask":
            yield self._event("permission.asked", sid, {"action": "task.explore", "role": "explorer"})
            response = self._permission_wait_response(session_id=sid, started_at=started_at, pending=session.pending_permissions)
            yield self._event("response.final", sid, response)
            yield self._event("session.status", sid, {"status": "idle"})
            return

        yield self._event("task.started", sid, {"task": "task.explore", "role": "explorer"})
        try:
            retrieval = self.subagents.explorer(prompt=clean_prompt, top_k=settings.top_k_examples)
        except Exception as e:
            logger.error(f"Explorer subagent failed: {e}")
            retrieval = {"examples": [], "scores": [], "config_errors": [f"explorer_error: {e}"]}
        retriever_config_errors = retrieval["config_errors"]
        agent_config_errors = settings.get_runtime_config_errors()
        runtime_config_errors = agent_config_errors + retriever_config_errors
        examples = retrieval["examples"]
        retrieval_top_scores = retrieval["scores"]
        yield self._event(
            "task.completed",
            sid,
            {"task": "task.explore", "role": "explorer", "hits": len(retrieval_top_scores)},
        )

        permission_state = self._check_permission(
            sid=sid,
            role="generator",
            action="task.generate",
            permission_replies=permission_replies,
            session=session,
        )
        if permission_state == "deny":
            response = self._permission_blocked_response(
                session_id=sid,
                started_at=started_at,
                reason="task.generate denied by permission policy",
                pending=session.pending_permissions,
            )
            yield self._event("response.final", sid, response)
            yield self._event("session.status", sid, {"status": "idle"})
            return
        if permission_state == "ask":
            yield self._event("permission.asked", sid, {"action": "task.generate", "role": "generator"})
            response = self._permission_wait_response(session_id=sid, started_at=started_at, pending=session.pending_permissions)
            yield self._event("response.final", sid, response)
            yield self._event("session.status", sid, {"status": "idle"})
            return

        yield self._event("task.started", sid, {"task": "task.generate", "role": "generator"})
        best_code = ""
        key_name = None
        generation_result = {}

        prompt_for_template_pick = self._build_template_pick_prompt(clean_prompt, session.answers)
        template_pick = self._pick_template_example(
            prompt=prompt_for_template_pick,
            examples=examples,
            scores=retrieval_top_scores,
        )
        if template_pick is not None:
            best_code = template_pick["code"]
            key_name = template_pick["key_name"]
            generation_result = {
                "text": template_pick["raw"],
                "source": "retriever_template",
                "attempts": 0,
                "error": "",
            }
            yield self._event("message.part.delta", sid, {"part": "code", "delta": template_pick["raw"]})
        else:
            try:
                generation_stream = self.subagents.generator_agent_stream(
                    prompt=clean_prompt,
                    language=language,
                    examples=examples,
                    answers=session.answers,
                )
            except Exception as e:
                logger.error(f"Generator subagent failed: {e}")
                generation_stream = iter([{
                    "type": "done",
                    "code": "",
                    "generation": {"error": f"generator_error: {e}"},
                    "error": str(e)
                }])

            for gen_event in generation_stream:
                if gen_event["type"] == "delta":
                    delta = gen_event["delta"]
                    best_code = gen_event["code"]
                    key_name = gen_event.get("key_name")
                    yield self._event("message.part.delta", sid, {"part": "code", "delta": delta})
                elif gen_event["type"] == "done":
                    best_code = gen_event["code"]
                    key_name = gen_event.get("key_name")
                    generation_result = gen_event.get("generation", {})
        if not generation_result:
            generation_result = {"source": "model", "attempts": 1, "error": ""}
        generation_source = generation_result.get("source", "model")
        generation_attempts = int(generation_result.get("attempts", 1) or 1)
        generation_error = generation_result.get("error", "")
        yield self._event("task.completed", sid, {"task": "task.generate", "role": "generator"})

        if not (best_code or "").strip():
            reason = generation_error or "agent_generation: empty output"
            response = self.response_formatter.format(
                session_id=sid,
                code="",
                status="error",
                questions=[],
                permission_requests=list(session.pending_permissions),
                errors=[reason],
                iterations=0,
                syntax_ok=False,
                static_ok=False,
                generation_source=generation_source,
                generation_attempts=generation_attempts,
                generation_error=reason,
                latency_ms=self._latency_ms(started_at),
                refine_stop_reason="empty_generation",
                retrieval_top_scores=retrieval_top_scores,
                retriever_config_errors=retriever_config_errors,
                runtime_config_errors=runtime_config_errors,
            )
            yield self._event("response.final", sid, response)
            yield self._event("session.status", sid, {"status": "idle"})
            return

        iterations = 0
        permission_state = self._check_permission(
            sid=sid,
            role="validator",
            action="task.validate",
            permission_replies=permission_replies,
            session=session,
        )
        if permission_state != "allow":
            if permission_state == "ask":
                yield self._event("permission.asked", sid, {"action": "task.validate", "role": "validator"})
                response = self._permission_wait_response(session_id=sid, started_at=started_at, pending=session.pending_permissions)
            else:
                response = self._permission_blocked_response(
                    session_id=sid,
                    started_at=started_at,
                    reason="task.validate denied by permission policy",
                    pending=session.pending_permissions,
                )
            yield self._event("response.final", sid, response)
            yield self._event("session.status", sid, {"status": "idle"})
            return

        yield self._event("task.started", sid, {"task": "task.validate", "role": "validator"})
        try:
            validation_state = self.subagents.validator_agent(code=best_code)
        except Exception as e:
            logger.error(f"Validator subagent failed: {e}")
            validation_state = {"syntax_ok": False, "static_ok": False, "errors": [f"validator_error: {e}"]}
        syntax_ok = validation_state["syntax_ok"]
        static_ok = validation_state["static_ok"]
        errors = validation_state["errors"]
        yield self._event("validation.updated", sid, {"syntax_ok": syntax_ok, "static_ok": static_ok, "errors": errors})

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
            logger.warning(f"[REFINE] Iteration {iterations}/{settings.max_refine_steps}. Validating found errors. Refactoring...")
            refined_raw = self.refiner.refine(best_code, errors)
            refined_code, refined_key_name = self.lowcode_contract.extract_lua_code(refined_raw)
            if refined_code.strip() == best_code.strip():
                same_code_streak += 1
            else:
                same_code_streak = 0

            best_code = refined_code
            if refined_key_name:
                key_name = refined_key_name
            validation_state = self.subagents.validator_agent(code=best_code)
            syntax_ok = validation_state["syntax_ok"]
            static_ok = validation_state["static_ok"]
            errors = validation_state["errors"]
            yield self._event(
                "validation.updated",
                sid,
                {
                    "syntax_ok": syntax_ok,
                    "static_ok": static_ok,
                    "errors": errors,
                    "iteration": iterations,
                },
            )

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
        if status != "ok":
            logger.error(f"[VALIDATE] Final validation status: {status}. Errors: {errors}")
        else:
            logger.info(f"[VALIDATE] Valid code generated. Status: {status}")
            
        # Save to session
        if hasattr(session, 'generated_code'):
            session.generated_code = best_code
            session.validator_errors = errors
        self.sessions.save(sid)

        final_payload = self.lowcode_contract.build_lowcode_json_string(best_code, key_name)
        response = self.response_formatter.format(
            session_id=sid,
            code=final_payload,
            status=status,
            questions=[],
            permission_requests=list(session.pending_permissions),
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
        yield self._event("task.completed", sid, {"task": "task.validate", "role": "validator", "syntax_ok": syntax_ok})
        yield self._event("response.final", sid, response)
        yield self._event("session.status", sid, {"status": "idle"})
        self._log_eval_report(response)
        return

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

    def _permission_wait_response(self, *, session_id: str, started_at: float, pending: list[str]) -> dict:
        return self.response_formatter.format(
            session_id=session_id,
            code="",
            status="need_permission",
            questions=[],
            permission_requests=list(pending),
            errors=[],
            iterations=0,
            syntax_ok=False,
            static_ok=False,
            generation_source="model",
            generation_attempts=0,
            generation_error="",
            latency_ms=self._latency_ms(started_at),
            refine_stop_reason="permission_asked",
            retrieval_top_scores=[],
        )

    def _permission_blocked_response(
        self,
        *,
        session_id: str,
        started_at: float,
        reason: str,
        pending: list[str],
    ) -> dict:
        return self.response_formatter.format(
            session_id=session_id,
            code="",
            status="error",
            questions=[],
            permission_requests=list(pending),
            errors=[reason],
            iterations=0,
            syntax_ok=False,
            static_ok=False,
            generation_source="model",
            generation_attempts=0,
            generation_error=reason,
            latency_ms=self._latency_ms(started_at),
            refine_stop_reason="permission_denied",
            retrieval_top_scores=[],
        )

    def _check_permission(
        self,
        *,
        sid: str,
        role: str,
        action: str,
        permission_replies: dict[str, str],
        session,
    ) -> str:
        decision = self.permission.evaluate(role=role, action=action, replies=permission_replies)
        if decision.decision == "ask":
            if action not in session.pending_permissions:
                session.pending_permissions.append(action)
        elif decision.decision == "deny":
            session.pending_permissions = [item for item in session.pending_permissions if item != action]
        return decision.decision

    @staticmethod
    def _event(event_type: str, session_id: str, payload: dict) -> dict:
        return {
            "type": event_type,
            "session_id": session_id,
            "payload": payload,
            "ts": int(time.time() * 1000),
        }

    def _pick_template_example(self, *, prompt: str, examples: list[str], scores: list[dict]) -> dict | None:
        # For recallTime -> unix intent, always prefer canonical local template.
        if self._is_recalltime_unix_prompt(prompt):
            raw = self._load_template_raw("iso_to_unix.lua")
            if raw:
                code, key_name = self.lowcode_contract.extract_lua_code(raw)
                if code.strip():
                    return {"raw": raw, "code": code, "key_name": key_name}

        if not examples or not scores:
            return None
        if len(examples) != len(scores):
            return None

        top_score = float(scores[0].get("score", 0.0) or 0.0)

        template_names = self._template_names()
        if not template_names:
            return None

        forced_template = self._forced_template_for_prompt(prompt)
        if forced_template and forced_template in template_names:
            for idx, item in enumerate(scores):
                if str(item.get("name", "")) != forced_template:
                    continue
                raw = self._load_template_raw(forced_template) or examples[idx]
                code, key_name = self.lowcode_contract.extract_lua_code(raw)
                if code.strip():
                    return {"raw": raw, "code": code, "key_name": key_name}
                break

        is_recall_unix = self._is_recalltime_unix_prompt(prompt)
        if is_recall_unix:
            for idx, item in enumerate(scores):
                name = str(item.get("name", ""))
                if name != "iso_to_unix.lua":
                    continue
                raw = self._load_template_raw(name) or examples[idx]
                code, key_name = self.lowcode_contract.extract_lua_code(raw)
                if code.strip():
                    return {"raw": raw, "code": code, "key_name": key_name}

        if top_score < 2.5:
            return None
        selected_idx: int | None = None
        selected_name = ""
        selected_score = -1.0
        for idx, item in enumerate(scores):
            name = str(item.get("name", ""))
            score = float(item.get("score", 0.0) or 0.0)
            if name not in template_names:
                continue
            if score < 2.5:
                continue
            if score < (top_score - 0.35):
                continue
            if is_recall_unix and name == "iso_to_unix.lua":
                selected_idx = idx
                selected_name = name
                selected_score = score
                break
            if score > selected_score:
                selected_idx = idx
                selected_name = name
                selected_score = score

        if selected_idx is None:
            return None

        raw = self._load_template_raw(selected_name) or examples[selected_idx]
        code, key_name = self.lowcode_contract.extract_lua_code(raw)
        if not code.strip():
            return None
        return {"raw": raw, "code": code, "key_name": key_name}

    @staticmethod
    def _is_recalltime_unix_prompt(prompt: str) -> bool:
        text = (prompt or "").lower()
        if "recalltime" not in text:
            return False
        return "unix" in text or "epoch" in text

    @staticmethod
    def _build_template_pick_prompt(prompt: str, answers: dict[str, str]) -> str:
        answers_text = "\n".join(value for value in answers.values() if value)
        if not answers_text:
            return prompt
        return f"{prompt}\n{answers_text}"

    def _forced_template_for_prompt(self, prompt: str) -> str:
        text = (prompt or "").lower()
        if self._is_recalltime_unix_prompt(text):
            return "iso_to_unix.lua"
        if ("email" in text or "emails" in text or "mail" in text) and (
            "послед" in text or "last" in text
        ):
            return "last_email.lua"
        if "try_count_n" in text:
            return "try_counter.lua"
        if ("счетчик" in text or "counter" in text) and (
            "попыт" in text or "attempt" in text or "итерац" in text
        ):
            return "try_counter.lua"
        return ""

    def _load_template_raw(self, template_name: str) -> str:
        templates_dir = Path(__file__).resolve().parents[2] / "kb" / "templates"
        file_path = templates_dir / template_name
        if not file_path.exists():
            return ""
        try:
            return file_path.read_text(encoding="utf-8")
        except Exception:
            return ""

    def _template_names(self) -> set[str]:
        if self._template_names_cache is not None:
            return self._template_names_cache

        templates_dir = Path(__file__).resolve().parents[2] / "kb" / "templates"
        names: set[str] = set()
        if templates_dir.exists():
            names = {file.name for file in templates_dir.glob("*.lua")}
        self._template_names_cache = names
        return names

