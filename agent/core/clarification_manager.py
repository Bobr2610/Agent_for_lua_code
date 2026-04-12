from agent.core.session_store import SessionState


class ClarificationManager:
    def apply_answers(self, session: SessionState, answers: dict[str, str]) -> None:
        session.answers.update(answers)

    def save_questions(self, session: SessionState, questions: list[str]) -> None:
        session.questions = questions
