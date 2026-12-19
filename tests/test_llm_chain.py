from src.gh_models import ChainLLM, LLMError


class Dead:
    name = "dead"

    def complete(self, *a, **k):
        raise LLMError("quota gone")


class Live:
    name = "live"
    last_model = "live:m"

    def complete(self, *a, **k):
        return '{"ok": true}'


def test_falls_through_to_next_provider_and_sticks():
    dead, live = Dead(), Live()
    chain = ChainLLM([dead, live])
    assert chain.complete("s", "p") == '{"ok": true}'
    assert chain.providers[0] is live  # the working provider is tried first next time
    assert chain.last_model == "live:m"


def test_all_dead_raises_clear_error():
    chain = ChainLLM([Dead(), Dead()])
    try:
        chain.complete("s", "p")
    except LLMError as exc:
        assert "Every AI provider failed" in str(exc)
    else:
        raise AssertionError("expected LLMError")
