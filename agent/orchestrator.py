import inspect
from loguru import logger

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
        sid, session = self.sessions.get_or_create(session_id)
        
        logger.info(f"======== [INTAKE] STARTED SESSION {sid} ========")

        clean_prompt = self.normalizer.normalize(prompt)
        language = self.normalizer.detect_language(clean_prompt)
        session.prompt_history.append(clean_prompt)
        self.clarification.apply_answers(session, clarification_answers)

        logger.info(f"[CLARIFY] Analyzing intent...")
        intent = self.intent.analyze(clean_prompt)
        if intent["need_clarification"] and not session.answers:
            logger.info(f"[CLARIFY] Questions required: {len(intent['questions'])}")
            self.clarification.save_questions(session, intent["questions"])
            return self.response_formatter.format(
                session_id=sid,
                code="",
                status="need_clarification",
                questions=intent["questions"],
                errors=[],
                iterations=0,
            )

        logger.info(f"[RETRIEVE] Searching templates...")
        examples = self.retriever.top_k(clean_prompt, settings.top_k_examples)
        logger.debug(f"[RETRIEVE] Examples found: {len(examples)}")
        
        gen_prompt = self.prompt_builder.build_generation_prompt(
            user_prompt=clean_prompt,
            language=language,
            examples=examples,
            answers=session.answers,
        )
        
        logger.info(f"[GENERATE] Calling generation model...")
        raw_response = self.generator.generate(gen_prompt)
        code, key_name = self.lowcode_contract.extract_lua_code(raw_response)

        best_code = code
        iterations = 0
        
        logger.info(f"[VALIDATE] Validating generated code...")
        syntax_ok, static_ok, errors = self.validator.validate_full(best_code)

        while not syntax_ok and iterations < settings.max_refine_steps:
            iterations += 1
            logger.warning(f"[REFINE] Iteration {iterations}/{settings.max_refine_steps}. Validating found errors. Refactoring...")
            refined_raw = self.refiner.refine(best_code, errors)
            best_code, refined_key_name = self.lowcode_contract.extract_lua_code(refined_raw)
            if refined_key_name:
                key_name = refined_key_name
            syntax_ok, static_ok, errors = self.validator.validate_full(best_code)

        status = "ok" if syntax_ok else ("partial" if best_code else "error")
        if status != "ok":
            logger.error(f"[VALIDATE] Final validation status: {status}. Errors: {errors}")
        else:
            logger.success(f"[VALIDATE] Valid code generated. Status: {status}")
            
        # Save to session
        if hasattr(session, 'generated_code'):
            session.generated_code = best_code
            session.validator_errors = errors
        self.sessions.save(sid)

        final_payload = self.lowcode_contract.build_lowcode_json_string(best_code, key_name)
        return self.response_formatter.format(
            session_id=sid,
            code=final_payload,
            status=status,
            questions=[],
            errors=errors,
            iterations=iterations,
            syntax_ok=syntax_ok,
            static_ok=static_ok,
        )
