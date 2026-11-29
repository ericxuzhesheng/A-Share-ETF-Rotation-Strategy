import sys

import pytest
import requests

from scripts import send_weekly_signal as weekly


@pytest.mark.parametrize("status,body,expected_error", [
    (200, b'{"code":0}', None),
    (200, b'{"code":40001}', "code=40001"),
    (200, b'{}', "integer code"),
    (200, b'{"code":false}', "integer code"),
    (200, b'not JSON', "Expecting value"),
    (503, b'', "503"),
])
def test_notification_outcome_reaches_weekly_entrypoint(monkeypatch, capsys, status, body, expected_error):
    monkeypatch.setattr(sys, "argv", ["send_weekly_signal.py", "--force-run"])
    monkeypatch.setattr(weekly, "run_pipeline", lambda **kw: {"data_cutoff": "2026-11-20", "next_execution_date": "2026-11-23"})
    monkeypatch.setattr(weekly, "get_markdown_lines", lambda _: ["signal"])
    monkeypatch.setattr(weekly, "ENABLE_WECHAT_PUSH", True)
    monkeypatch.setattr(weekly, "SERVERCHAN_SENDKEY", "dummy-test-key")
    response = requests.Response()
    response.status_code = status
    response._content = body
    monkeypatch.setattr(weekly.requests, "post", lambda *args, **kwargs: response)
    if expected_error is None:
        weekly.main()
        assert "ServerChan accepted" in capsys.readouterr().out
    else:
        with pytest.raises((ValueError, RuntimeError), match=expected_error):
            weekly.main()
        assert "ServerChan accepted" not in capsys.readouterr().out


def test_historical_run_passes_data_cutoff_without_retuning(monkeypatch):
    calls = []
    monkeypatch.setattr(sys, "argv", ["send_weekly_signal.py", "--date", "2026-09-30", "--force-run"])
    monkeypatch.setattr(weekly, "run_pipeline", lambda **kwargs: calls.append(kwargs))
    monkeypatch.setattr(weekly, "NOTIFY_AFTER_WEEKLY_SIGNAL", False)
    weekly.main()
    assert calls == [{"as_of": "2026-09-30", "output_dir": weekly.OUTPUT_DIR}]


def test_closed_session_never_fetches_or_notifies(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["send_weekly_signal.py", "--date", "2026-09-25"])
    monkeypatch.setattr(weekly, "is_last_trading_day_of_week", lambda date: False)
    def unexpected(*args, **kwargs):
        pytest.fail("A closed session must not fetch data or notify")
    monkeypatch.setattr(weekly, "run_pipeline", unexpected)
    monkeypatch.setattr(weekly, "push_serverchan_notification", unexpected)
    with pytest.raises(SystemExit) as result:
        weekly.main()
    assert result.value.code == 0
