from app.llm.prompts import NO_INFORMATION_ANSWER
from app.services.ask_service import answer_with_chunks
from tests.fakes import FAKE_CHUNK, FakeLLM


def test_refusal_with_retrieved_chunks():
    llm = FakeLLM(NO_INFORMATION_ANSWER)
    result = answer_with_chunks(
        "Ai là người phát minh ra bóng đèn?",
        [FAKE_CHUNK],
        "test-refusal",
        llm,
    )

    assert result.status == "no_information"
    assert result.answer == NO_INFORMATION_ANSWER
    assert result.sources == []
    assert result.request_id == "test-refusal"
    assert len(llm.calls) == 1