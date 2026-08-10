from agentos.core.llm_client import MockLLM, LLMResponse

def test_mock_llm_returns_scripted_response():
    mock = MockLLM()
    mock.add_response(LLMResponse(content="hello", tool_calls=[]))
    resp = mock.chat(messages=[{"role": "user", "content": "hi"}], tools=[])
    assert resp.content == "hello"
    assert resp.has_tool_call is False

def test_mock_llm_returns_tool_call():
    mock = MockLLM()
    mock.add_response(LLMResponse(
        content="",
        tool_calls=[{"name": "read_file", "arguments": {"path": "a.py"}}],
    ))
    resp = mock.chat(messages=[], tools=[])
    assert resp.has_tool_call is True
    assert resp.tool_calls[0]["name"] == "read_file"

def test_mock_llm_pattern_match():
    mock = MockLLM()
    mock.add_pattern("list files", LLMResponse(content="I'll list files", tool_calls=[]))
    resp = mock.chat(messages=[{"role": "user", "content": "please list files"}], tools=[])
    assert resp.content == "I'll list files"

def test_mock_llm_exhausted_raises():
    import pytest
    mock = MockLLM()
    with pytest.raises(RuntimeError):
        mock.chat(messages=[], tools=[])
