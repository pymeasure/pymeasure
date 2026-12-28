#
# This file is part of the PyMeasure package.
#
# Copyright (c) 2013-2026 PyMeasure Developers
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
# THE SOFTWARE.
#
import importlib
import logging
import os
import tempfile
import threading
from time import sleep

import pytest
from data.procedure_for_testing import RandomProcedure

from pymeasure.experiment import Listener, Procedure
from pymeasure.experiment import workers as workers_module
from pymeasure.experiment.procedure import ProcedureStatus
from pymeasure.experiment.results import Results
from pymeasure.experiment.workers import Worker

tcp_libs_available = bool(importlib.util.find_spec('cloudpickle')
                          and importlib.util.find_spec('zmq'))


def test_worker_without_tcp_libraries_runs_without_publisher(monkeypatch):
    """A port alone must not require ZMQ/cloudpickle; publishing simply degrades."""
    procedure = RandomProcedure()
    fd, file = tempfile.mkstemp()
    os.close(fd)
    os.unlink(file)
    results = Results(procedure, file)

    monkeypatch.setattr(workers_module, "zmq", None)
    monkeypatch.setattr(workers_module, "cloudpickle", None)

    worker = Worker(results, port=5889)
    assert worker.context is None
    assert worker.publisher is None

    # Emitting still updates the monitor queue and never tries to publish.
    worker.emit('progress', 42.0)
    assert worker.monitor_queue.get(timeout=1) == ('progress', 42.0)


def test_worker_stop():
    procedure = RandomProcedure()
    fd, file = tempfile.mkstemp()
    os.close(fd)
    os.unlink(file)
    results = Results(procedure, file)
    worker = Worker(results)
    worker.start()
    worker.stop()
    assert worker.should_stop()
    worker.join()


def test_worker_finish():
    procedure = RandomProcedure()
    procedure.iterations = 100
    procedure.delay = 0.001
    fd, file = tempfile.mkstemp()
    os.close(fd)
    os.unlink(file)
    results = Results(procedure, file)
    worker = Worker(results)
    worker.start()
    worker.join(timeout=20.0)

    assert not worker.is_alive()

    new_results = Results.load(file, procedure_class=RandomProcedure)
    assert new_results.data is not None
    assert new_results.data.shape == (100, 2)


def test_worker_closes_file_after_finishing():
    procedure = RandomProcedure()
    procedure.iterations = 100
    procedure.delay = 0.001
    fd, file = tempfile.mkstemp()
    os.close(fd)
    os.unlink(file)
    results = Results(procedure, file)
    worker = Worker(results)
    worker.start()
    worker.join(timeout=20.0)

    # Test if the file has been properly closed by removing the file
    os.remove(file)


def test_worker_leaves_no_thread_behind(tmp_path):
    worker = Worker(Results(RandomProcedure(), str(tmp_path / 'data.csv')))
    threads = set(threading.enumerate())
    worker.start()
    # Worker.join() can return just before the thread ends
    threading.Thread.join(worker, timeout=20.0)
    assert set(threading.enumerate()) <= threads


@pytest.mark.skipif(not tcp_libs_available,
                    reason='TCP communication packages not installed')
def test_zmq_does_not_crash_worker(caplog):
    """Check that a ZMQ serialisation usage error does not cause a crash.

    See https://github.com/ralph-group/pymeasure/issues/168
    """
    procedure = RandomProcedure()
    fd, file = tempfile.mkstemp()
    os.close(fd)
    os.unlink(file)
    results = Results(procedure, file)
    # If we define a port here we get ZMQ communication
    # if cloudpickle is installed
    worker = Worker(results, port=5888, log_level=logging.DEBUG)
    worker.start()
    worker.join(timeout=20.0)  # give it enough time to finish the procedure
    assert procedure.status == ProcedureStatus.FINISHED
    del worker  # make sure to clean up, reduce the possibility of test
    # dependencies via left-over sockets


@pytest.mark.skipif(not tcp_libs_available,
                    reason='TCP communication packages not installed')
def test_zmq_topic_filtering_works(caplog):

    class ThreeEmitsProcedure(Procedure):
        def execute(self):
            self.emit('results', 'Data 1')
            self.emit('progress', 33)
            self.emit('results', 'Data 2')
            self.emit('progress', 66)
            self.emit('results', 'Data 3')
            self.emit('progress', 99)

    procedure = ThreeEmitsProcedure()
    fd, file = tempfile.mkstemp()
    os.close(fd)
    os.unlink(file)
    results = Results(procedure, file)
    received = []
    worker = Worker(results, port=5888, log_level=logging.DEBUG)
    listener = Listener(port=5888, topic='results', timeout=4.0)
    sleep(4.0)  # leave time for subscriber and publisher to establish a connection
    worker.start()
    while True:
        if not listener.message_waiting():
            break
        topic, record = listener.receive()
        received.append((topic, record))
    worker.join(timeout=20.0)  # give it enough time to finish the procedure
    assert procedure.status == ProcedureStatus.FINISHED
    assert len(received) == 3
    assert all(item[0] == 'results' for item in received)
