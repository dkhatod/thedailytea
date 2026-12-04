"""A failed recorder must not remove another process's socket."""

import os
import socket
import tempfile
from pathlib import Path

from app.telemetry import PerformanceRecorder


def test_stale_socket_is_recovered_on_restart():
    with tempfile.TemporaryDirectory(dir=os.path.join(os.sep, "tmp")) as directory:
        recorder = PerformanceRecorder(Path(directory), worker_id="test")
        stale = socket.socket(socket.AF_UNIX)
        stale.bind(str(recorder.socket_path))
        stale.close()
        recorder.start()
        try:
            with socket.socket(socket.AF_UNIX) as client:
                client.settimeout(2)
                client.connect(str(recorder.socket_path))
                client.sendall(b'{"command":"report","job_id":"123"}\n')
                assert b'"spans"' in client.recv(4096)
        finally:
            recorder.close()


def test_existing_socket_path_is_not_removed():
    with tempfile.TemporaryDirectory(dir=".") as directory:
        recorder = PerformanceRecorder(Path(directory), worker_id="test")
        recorder.socket_path.write_text("owned elsewhere")
        recorder.start()
        recorder.close()
        assert recorder.socket_path.read_text() == "owned elsewhere"
        assert not recorder.database_path.exists()
