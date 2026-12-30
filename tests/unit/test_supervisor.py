from __future__ import annotations

import os
import signal
import subprocess
import sys
from typing import Any
from unittest.mock import MagicMock

import pytest

from litestar_granian.supervisor import (
    _CREATE_NEW_PROCESS_GROUP,
    GranianSupervisor,
    SignalForwarder,
    _map_exit_code,
)
from tests.integration import _runtime as runtime_helpers

posix_only = pytest.mark.skipif(sys.platform == "win32", reason="exercises the POSIX supervisor path")


@posix_only
def test_supervisor_starts_new_posix_session(monkeypatch: pytest.MonkeyPatch) -> None:
    process = MagicMock(pid=123, returncode=0)
    process.wait.return_value = 0
    popen = MagicMock(return_value=process)
    monkeypatch.setattr(subprocess, "Popen", popen)

    exit_code = GranianSupervisor(["python", "-m", "granian", "app:app"], kill_timeout=5).run()

    assert exit_code == 0
    popen.assert_called_once_with(
        ["python", "-m", "granian", "app:app"],
        start_new_session=True,
    )
    process.wait.assert_called_once_with()


@posix_only
def test_supervisor_passes_child_environment_and_file_descriptors(monkeypatch: pytest.MonkeyPatch) -> None:
    process = MagicMock(pid=123, returncode=0)
    process.wait.return_value = 0
    popen = MagicMock(return_value=process)
    monkeypatch.setattr(subprocess, "Popen", popen)

    exit_code = GranianSupervisor(
        ["python", "-m", "litestar_granian._runner", "app:app"],
        kill_timeout=5,
        environment={"COMPAT": "1"},
        pass_fds=(7,),
    ).run()

    assert exit_code == 0
    child_environment = popen.call_args.kwargs["env"]
    assert child_environment["COMPAT"] == "1"
    assert popen.call_args.kwargs["pass_fds"] == (7,)


@posix_only
def test_supervisor_removes_none_environment_entries_from_child(monkeypatch: pytest.MonkeyPatch) -> None:
    process = MagicMock(pid=123, returncode=0)
    process.wait.return_value = 0
    popen = MagicMock(return_value=process)
    monkeypatch.setenv("GRANIAN_BLOCKING_THREADS", "4")
    monkeypatch.setenv("KEEP_ME", "yes")
    monkeypatch.setattr(subprocess, "Popen", popen)

    exit_code = GranianSupervisor(
        ["python", "-m", "granian", "app:app"],
        kill_timeout=5,
        environment={"GRANIAN_BLOCKING_THREADS": None, "EXTRA": "1"},
    ).run()

    assert exit_code == 0
    child_environment = popen.call_args.kwargs["env"]
    assert "GRANIAN_BLOCKING_THREADS" not in child_environment
    assert child_environment["KEEP_ME"] == "yes"
    assert child_environment["EXTRA"] == "1"
    assert os.environ["GRANIAN_BLOCKING_THREADS"] == "4"


@posix_only
def test_pending_termination_signal_is_forwarded_after_child_attachment(monkeypatch: pytest.MonkeyPatch) -> None:
    process = MagicMock(pid=123, returncode=0)
    process.wait.return_value = 0
    process.poll.return_value = None
    popen = MagicMock(return_value=process)
    kill = MagicMock()
    monkeypatch.setattr(subprocess, "Popen", popen)
    monkeypatch.setattr(os, "kill", kill)
    monkeypatch.setattr(signal, "setitimer", MagicMock())

    supervisor = GranianSupervisor(["granian", "app:app"], kill_timeout=5)
    supervisor.forward(signal.SIGTERM)
    supervisor.run()

    kill.assert_called_once_with(123, signal.SIGTERM)


@posix_only
def test_repeated_termination_signal_kills_process_group(monkeypatch: pytest.MonkeyPatch) -> None:
    process = MagicMock(pid=123)
    process.poll.return_value = None
    kill = MagicMock()
    killpg = MagicMock()
    monkeypatch.setattr(os, "kill", kill)
    monkeypatch.setattr(os, "killpg", killpg)
    monkeypatch.setattr(signal, "setitimer", MagicMock())
    supervisor = GranianSupervisor(["granian", "app:app"], kill_timeout=5)
    supervisor._process = process

    supervisor.forward(signal.SIGINT)
    supervisor.forward(signal.SIGTERM)

    kill.assert_called_once_with(123, signal.SIGINT)
    killpg.assert_called_once_with(123, signal.SIGKILL)


@pytest.mark.skipif(not hasattr(signal, "SIGHUP"), reason="POSIX only")
def test_sighup_is_forwarded_without_starting_shutdown(monkeypatch: pytest.MonkeyPatch) -> None:
    process = MagicMock(pid=123)
    process.poll.return_value = None
    kill = MagicMock()
    killpg = MagicMock()
    setitimer = MagicMock()
    monkeypatch.setattr(os, "kill", kill)
    monkeypatch.setattr(os, "killpg", killpg)
    monkeypatch.setattr(signal, "setitimer", setitimer)
    supervisor = GranianSupervisor(["granian", "app:app"], kill_timeout=5)
    supervisor._process = process
    supervisor._alarm_installed = True

    supervisor.forward(signal.SIGHUP)

    kill.assert_called_once_with(123, signal.SIGHUP)
    killpg.assert_not_called()
    assert supervisor._termination_forwarded is False
    assert supervisor.deadline is None
    setitimer.assert_not_called()


@posix_only
def test_first_termination_signal_arms_kill_deadline_timer(monkeypatch: pytest.MonkeyPatch) -> None:
    process = MagicMock(pid=123)
    process.wait.return_value = 0
    process.poll.return_value = None
    setitimer = MagicMock()
    monkeypatch.setattr(subprocess, "Popen", MagicMock(return_value=process))
    monkeypatch.setattr(os, "kill", MagicMock())
    monkeypatch.setattr(signal, "setitimer", setitimer)

    supervisor = GranianSupervisor(["granian", "app:app"], kill_timeout=5)
    supervisor.forward(signal.SIGTERM)
    supervisor.run()

    assert [call.args for call in setitimer.call_args_list] == [
        (signal.ITIMER_REAL, 10.0),
        (signal.ITIMER_REAL, 0),
    ]
    assert supervisor.deadline is None


@posix_only
def test_kill_deadline_alarm_kills_process_group(monkeypatch: pytest.MonkeyPatch) -> None:
    process = MagicMock(pid=123)
    process.poll.return_value = None
    handlers: dict[int, Any] = {}

    def record_handler(signum: int, handler: Any) -> Any:
        previous = handlers.get(signum)
        handlers[signum] = handler
        return previous

    def expire_deadline(*_args: Any, **_kwargs: Any) -> int:
        handlers[signal.SIGALRM](signal.SIGALRM, None)
        return -signal.SIGKILL

    process.wait.side_effect = expire_deadline
    kill = MagicMock()
    killpg = MagicMock()
    monkeypatch.setattr(subprocess, "Popen", MagicMock(return_value=process))
    monkeypatch.setattr(os, "kill", kill)
    monkeypatch.setattr(os, "killpg", killpg)
    monkeypatch.setattr(signal, "signal", MagicMock(side_effect=record_handler))
    monkeypatch.setattr(signal, "setitimer", MagicMock())

    supervisor = GranianSupervisor(["granian", "app:app"], kill_timeout=5)
    supervisor.forward(signal.SIGTERM)
    exit_code = supervisor.run()

    assert exit_code == 128 + signal.SIGKILL
    kill.assert_called_once_with(123, signal.SIGTERM)
    killpg.assert_called_once_with(123, signal.SIGKILL)


@posix_only
def test_run_restores_previous_alarm_handler(monkeypatch: pytest.MonkeyPatch) -> None:
    process = MagicMock(pid=123)
    process.wait.return_value = 0
    process.poll.return_value = None
    previous = MagicMock()
    signal_api = MagicMock(return_value=previous)
    setitimer = MagicMock()
    monkeypatch.setattr(subprocess, "Popen", MagicMock(return_value=process))
    monkeypatch.setattr(signal, "signal", signal_api)
    monkeypatch.setattr(signal, "setitimer", setitimer)

    GranianSupervisor(["granian", "app:app"], kill_timeout=5).run()

    installed, restored = signal_api.call_args_list
    assert installed.args[0] == signal.SIGALRM
    assert callable(installed.args[1])
    assert restored.args == (signal.SIGALRM, previous)
    assert [call.args for call in setitimer.call_args_list] == [(signal.ITIMER_REAL, 0)]


@posix_only
def test_run_restores_default_alarm_handler_when_previous_is_foreign(monkeypatch: pytest.MonkeyPatch) -> None:
    process = MagicMock(pid=123)
    process.wait.return_value = 0
    process.poll.return_value = None
    signal_api = MagicMock(return_value=None)
    monkeypatch.setattr(subprocess, "Popen", MagicMock(return_value=process))
    monkeypatch.setattr(signal, "signal", signal_api)
    monkeypatch.setattr(signal, "setitimer", MagicMock())

    GranianSupervisor(["granian", "app:app"], kill_timeout=5).run()

    assert signal_api.call_args_list[-1].args == (signal.SIGALRM, signal.SIG_DFL)


@posix_only
def test_forward_after_child_exit_leaves_the_reaped_group_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    process = MagicMock(pid=123)
    process.poll.return_value = 0
    kill = MagicMock()
    killpg = MagicMock()
    setitimer = MagicMock()
    monkeypatch.setattr(os, "kill", kill)
    monkeypatch.setattr(os, "killpg", killpg)
    monkeypatch.setattr(signal, "setitimer", setitimer)
    supervisor = GranianSupervisor(["granian", "app:app"], kill_timeout=5)
    supervisor._process = process
    supervisor._alarm_installed = True

    supervisor.forward(signal.SIGINT)
    supervisor.forward(signal.SIGINT)

    kill.assert_not_called()
    killpg.assert_not_called()
    setitimer.assert_not_called()
    assert supervisor._termination_forwarded is False


@posix_only
def test_kill_group_after_child_exit_leaves_the_reaped_group_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    process = MagicMock(pid=123)
    process.poll.return_value = 0
    killpg = MagicMock()
    monkeypatch.setattr(os, "killpg", killpg)
    supervisor = GranianSupervisor(["granian", "app:app"], kill_timeout=5)
    supervisor._process = process

    supervisor._kill_group()

    killpg.assert_not_called()


@posix_only
def test_process_lookup_error_from_kill_does_not_propagate(monkeypatch: pytest.MonkeyPatch) -> None:
    process = MagicMock(pid=123)
    process.poll.return_value = None
    kill = MagicMock(side_effect=ProcessLookupError)
    killpg = MagicMock(side_effect=ProcessLookupError)
    monkeypatch.setattr(os, "kill", kill)
    monkeypatch.setattr(os, "killpg", killpg)
    monkeypatch.setattr(signal, "setitimer", MagicMock())
    supervisor = GranianSupervisor(["granian", "app:app"], kill_timeout=5)
    supervisor._process = process

    supervisor.forward(signal.SIGTERM)
    supervisor._kill_group()

    kill.assert_called_once_with(123, signal.SIGTERM)
    killpg.assert_called_once_with(123, signal.SIGKILL)


@posix_only
def test_failed_wait_kills_and_reaps_process_group(monkeypatch: pytest.MonkeyPatch) -> None:
    process = MagicMock(pid=123)
    process.wait.side_effect = [RuntimeError("wait failed"), -signal.SIGKILL]
    process.poll.return_value = None
    killpg = MagicMock()
    monkeypatch.setattr(subprocess, "Popen", MagicMock(return_value=process))
    monkeypatch.setattr(os, "killpg", killpg)

    with pytest.raises(RuntimeError, match="wait failed"):
        GranianSupervisor(["granian", "app:app"], kill_timeout=5).run()

    killpg.assert_called_once_with(123, signal.SIGKILL)
    assert [call.kwargs for call in process.wait.call_args_list] == [{}, {"timeout": 1.0}]


@posix_only
def test_popen_failure_restores_alarm_handler_without_killing(monkeypatch: pytest.MonkeyPatch) -> None:
    previous = MagicMock()
    signal_api = MagicMock(return_value=previous)
    setitimer = MagicMock()
    killpg = MagicMock()
    monkeypatch.setattr(subprocess, "Popen", MagicMock(side_effect=OSError("spawn failed")))
    monkeypatch.setattr(signal, "signal", signal_api)
    monkeypatch.setattr(signal, "setitimer", setitimer)
    monkeypatch.setattr(os, "killpg", killpg)

    with pytest.raises(OSError, match="spawn failed"):
        GranianSupervisor(["granian", "app:app"], kill_timeout=5).run()

    killpg.assert_not_called()
    assert signal_api.call_args_list[-1].args == (signal.SIGALRM, previous)
    assert [call.args for call in setitimer.call_args_list] == [(signal.ITIMER_REAL, 0)]


@posix_only
def test_pending_signal_failure_kills_child_and_restores_alarm(monkeypatch: pytest.MonkeyPatch) -> None:
    process = MagicMock(pid=123)
    process.poll.return_value = None
    process.wait.return_value = -signal.SIGKILL
    previous = MagicMock()
    signal_api = MagicMock(return_value=previous)
    setitimer = MagicMock()
    killpg = MagicMock()
    monkeypatch.setattr(subprocess, "Popen", MagicMock(return_value=process))
    monkeypatch.setattr(os, "kill", MagicMock(side_effect=RuntimeError("signal failed")))
    monkeypatch.setattr(os, "killpg", killpg)
    monkeypatch.setattr(signal, "signal", signal_api)
    monkeypatch.setattr(signal, "setitimer", setitimer)

    supervisor = GranianSupervisor(["granian", "app:app"], kill_timeout=5)
    supervisor.forward(signal.SIGTERM)
    with pytest.raises(RuntimeError, match="signal failed"):
        supervisor.run()

    killpg.assert_called_once_with(123, signal.SIGKILL)
    process.wait.assert_called_once_with(timeout=1.0)
    assert signal_api.call_args_list[-1].args == (signal.SIGALRM, previous)


def test_windows_uses_process_group_and_list_taskkill(monkeypatch: pytest.MonkeyPatch) -> None:
    process = MagicMock(pid=456)
    process.wait.return_value = 1
    process.poll.return_value = None
    popen = MagicMock(return_value=process)
    taskkill = MagicMock()
    monkeypatch.setattr(subprocess, "Popen", popen)
    monkeypatch.setattr(subprocess, "run", taskkill)
    monkeypatch.setattr(
        "litestar_granian.supervisor.shutil.which",
        MagicMock(return_value=r"C:\Windows\System32\taskkill.exe"),
    )

    supervisor = GranianSupervisor(["granian", "app:app"], kill_timeout=5, platform="win32")
    supervisor._process = process
    supervisor.forward(signal.SIGTERM)
    supervisor.forward(signal.SIGTERM)
    supervisor._process = None
    exit_code = supervisor.run()

    assert exit_code == 1
    popen.assert_called_once_with(
        ["granian", "app:app"],
        creationflags=_CREATE_NEW_PROCESS_GROUP,
    )
    taskkill.assert_called_once_with(
        [r"C:\Windows\System32\taskkill.exe", "/PID", "456", "/T", "/F"],
        check=False,
    )


def test_windows_expired_deadline_kills_process_group(monkeypatch: pytest.MonkeyPatch) -> None:
    process = MagicMock(pid=456)
    process.poll.return_value = None
    process.wait.side_effect = [subprocess.TimeoutExpired("granian", 0.1), -9]
    popen = MagicMock(return_value=process)
    taskkill = MagicMock()
    monotonic = MagicMock(side_effect=[10.0, 21.0])
    monkeypatch.setattr(subprocess, "Popen", popen)
    monkeypatch.setattr(subprocess, "run", taskkill)
    monkeypatch.setattr("litestar_granian.supervisor._monotonic", monotonic)
    monkeypatch.setattr(
        "litestar_granian.supervisor.shutil.which",
        MagicMock(return_value=r"C:\Windows\System32\taskkill.exe"),
    )

    supervisor = GranianSupervisor(["granian", "app:app"], kill_timeout=5, platform="win32")
    supervisor.forward(signal.SIGTERM)
    exit_code = supervisor.run()

    assert exit_code == 128 + 9
    assert supervisor.deadline == pytest.approx(20.0)
    process.send_signal.assert_called_once()
    taskkill.assert_called_once_with(
        [r"C:\Windows\System32\taskkill.exe", "/PID", "456", "/T", "/F"],
        check=False,
    )


def test_signal_forwarder_restores_every_installed_handler(monkeypatch: pytest.MonkeyPatch) -> None:
    supervisor = MagicMock()
    original = object()
    signal_api = MagicMock(return_value=original)
    monkeypatch.setattr(signal, "signal", signal_api)
    forwarder = SignalForwarder(supervisor)

    forwarder.install()
    forwarder.restore()

    installed = [call.args[0] for call in signal_api.call_args_list[: len(forwarder.signals)]]
    restored = signal_api.call_args_list[len(forwarder.signals) :]
    assert installed == list(forwarder.signals)
    assert [call.args for call in restored] == [(signum, original) for signum in forwarder.signals]
    signal_api.reset_mock()
    forwarder.restore()

    signal_api.assert_not_called()


def test_signal_forwarder_restores_handlers_that_python_did_not_install(monkeypatch: pytest.MonkeyPatch) -> None:
    signal_api = MagicMock(return_value=None)
    monkeypatch.setattr(signal, "signal", signal_api)
    forwarder = SignalForwarder(MagicMock())

    forwarder.install()
    signal_api.reset_mock()
    forwarder.restore()

    assert [call.args for call in signal_api.call_args_list] == [
        (signum, signal.SIG_DFL) for signum in forwarder.signals
    ]


@pytest.mark.parametrize(
    ("returncode", "expected"),
    [(0, 0), (3, 3), (-signal.SIGTERM, 128 + signal.SIGTERM)],
)
def test_exit_code_mapping(returncode: int, expected: int) -> None:
    assert _map_exit_code(returncode) == expected


def test_windows_descendants_ignores_preexisting_processes_after_pid_reuse(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    csv_output = (
        '"ProcessId","ParentProcessId","CreationTicks"\n'
        '"0","0",""\n'
        '"4","0","100"\n'
        '"2112","5120","1000"\n'
        '"6960","2112","850"\n'
        '"7008","2112","860"\n'
        '"7056","2112","870"\n'
        '"7080","2112","880"\n'
        '"4472","2112","1000"\n'
        '"6556","4472","1001"\n'
        '"6948","6556","1002"\n'
        '"7104","6948","1003"\n'
        '"8000","6948","950"'
    )
    monkeypatch.setattr(runtime_helpers.sys, "platform", "win32")
    monkeypatch.setattr(runtime_helpers, "_WINDOWS_CREATION_TICKS", {})
    monkeypatch.setattr(
        runtime_helpers.shutil,
        "which",
        MagicMock(return_value=r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"),
    )
    monkeypatch.setattr(
        runtime_helpers.subprocess,
        "check_output",
        MagicMock(return_value=csv_output),
    )

    found = runtime_helpers.descendants(2112)

    assert found == {4472, 6556, 6948, 7104}
    assert runtime_helpers._WINDOWS_CREATION_TICKS == {
        2112: 1000,
        4472: 1000,
        6556: 1001,
        6948: 1002,
        7104: 1003,
    }


def test_windows_wait_for_descendants_to_exit_handles_recycled_pids(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    initial_csv = (
        '"ProcessId","ParentProcessId","CreationTicks"\n'
        '"2112","5120","1000"\n'
        '"4472","2112","1001"\n'
        '"6556","4472","1002"'
    )
    mid_teardown_csv = (
        '"ProcessId","ParentProcessId","CreationTicks"\n'
        '"2112","800","2000"\n'
        '"9000","2112","2001"\n'
        '"4472","800","2002"\n'
        '"6556","4472","1002"'
    )
    final_csv = (
        '"ProcessId","ParentProcessId","CreationTicks"\n"2112","800","2000"\n"9000","2112","2001"\n"4472","800","2002"'
    )
    check_output = MagicMock(side_effect=[initial_csv, mid_teardown_csv, final_csv, final_csv])
    monkeypatch.setattr(runtime_helpers.sys, "platform", "win32")
    monkeypatch.setattr(runtime_helpers, "_WINDOWS_CREATION_TICKS", {})
    monkeypatch.setattr(
        runtime_helpers.shutil,
        "which",
        MagicMock(return_value=r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"),
    )
    monkeypatch.setattr(runtime_helpers.subprocess, "check_output", check_output)
    monkeypatch.setattr(runtime_helpers, "_sleep", MagicMock())

    pids = runtime_helpers.descendants(2112)
    runtime_helpers.wait_for_descendants_to_exit(pids, parent_pid=2112)

    assert pids == {4472, 6556}
    assert runtime_helpers.pid_exists(4472) is False
    assert check_output.call_count == 4


def test_windows_wait_for_descendants_to_exit_reports_surviving_descendant(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    snapshot_csv = '"ProcessId","ParentProcessId","CreationTicks"\n"2112","5120","1000"\n"4472","2112","1001"'
    monkeypatch.setattr(runtime_helpers.sys, "platform", "win32")
    monkeypatch.setattr(runtime_helpers, "_WINDOWS_CREATION_TICKS", {})
    monkeypatch.setattr(
        runtime_helpers.shutil,
        "which",
        MagicMock(return_value=r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"),
    )
    monkeypatch.setattr(
        runtime_helpers.subprocess,
        "check_output",
        MagicMock(return_value=snapshot_csv),
    )
    monkeypatch.setattr(runtime_helpers, "_monotonic", MagicMock(side_effect=[10.0, 16.0]))
    monkeypatch.setattr(runtime_helpers, "_sleep", MagicMock())

    pids = runtime_helpers.descendants(2112)
    with pytest.raises(AssertionError, match=r"Granian descendants did not exit: \[4472\]"):
        runtime_helpers.wait_for_descendants_to_exit(pids, parent_pid=2112)
