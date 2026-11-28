# SPDX-License-Identifier: GPL-3.0-only
import contextlib
from dataclasses import replace
import hashlib
import http.server
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch

import model_setup


class ModelArtifact(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='pinned model fixture ')
        self.addCleanup(self.tmp.cleanup)
        self.store = Path(self.tmp.name) / 'models'
        self.payload = b'SYNTHETIC GGUF artifact bytes; not model weights'
        self.spec = replace(model_setup.MODEL, size_bytes=len(self.payload),
                            sha256=hashlib.sha256(self.payload).hexdigest())

    def make_artifact(self):
        manifest = self.store / self.spec.manifest
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text(json.dumps({
            'schemaVersion': 2,
            'layers': [
                {'mediaType': 'application/vnd.ollama.image.template', 'digest': 'sha256:' + '0' * 64, 'size': 1},
                {'mediaType': model_setup.MODEL_LAYER, 'digest': 'sha256:' + self.spec.sha256, 'size': len(self.payload)},
            ],
        }))
        blob = self.store / 'blobs' / ('sha256-' + self.spec.sha256)
        blob.parent.mkdir(parents=True, exist_ok=True)
        blob.write_bytes(self.payload)
        return manifest, blob

    def test_exact_upstream_identity_is_generation_not_embeddings(self):
        details = model_setup.plan()
        self.assertEqual(details['repository'], 'AtomicChat/LFM3-1.7B-Uncensored-GGUF')
        self.assertEqual(details['revision'], '3ad712542eb9de349dbd28f2739b69c925cdec7d')
        self.assertEqual(details['filename'], 'LFM3-1.7B-Uncensored-AD-Q4_K_M.gguf')
        self.assertEqual(details['size_bytes'], 1132208000)
        self.assertEqual(details['sha256'], 'b22df65673b54ed326f18f74826d76f3b65dadc237ffd6306cd52be04544827d')
        self.assertEqual(details['reference'], 'hf.co/AtomicChat/LFM3-1.7B-Uncensored-GGUF:LFM3-1.7B-Uncensored-AD-Q4_K_M.gguf')
        self.assertEqual(details['task'], 'text-generation')
        self.assertFalse(details['used_for_embeddings'])

    def test_verify_complete_blob_and_manifest(self):
        self.make_artifact()
        result = model_setup.verify_artifact(self.store, self.spec)
        self.assertTrue(result['verified'])
        self.assertEqual(result['size_bytes'], len(self.payload))
        self.assertEqual(result['sha256'], self.spec.sha256)
        self.assertFalse(result['used_for_embeddings'])

    def test_changed_blob_and_wrong_manifest_are_rejected(self):
        manifest, blob = self.make_artifact()
        changed = b'X' * len(self.payload)
        blob.write_bytes(changed)
        with self.assertRaisesRegex(ValueError, 'checksum'):
            model_setup.verify_artifact(self.store, self.spec)
        blob.write_bytes(self.payload)
        data = json.loads(manifest.read_text())
        data['layers'][1]['digest'] = 'sha256:' + '0' * 64
        manifest.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, 'pinned AtomicChat'):
            model_setup.verify_artifact(self.store, self.spec)

    def test_symlink_blob_is_not_followed(self):
        _, blob = self.make_artifact()
        target = Path(self.tmp.name) / 'outside.gguf'
        blob.rename(target)
        blob.symlink_to(target)
        with self.assertRaises(OSError):
            model_setup.verify_artifact(self.store, self.spec)

    def test_existing_verified_artifact_needs_no_network(self):
        _, blob = self.make_artifact()
        with patch.object(model_setup, 'MODEL', self.spec), \
                patch('network_permission.ask', side_effect=AssertionError('network prompt')), \
                patch('model_setup.subprocess.run', side_effect=AssertionError('pull')):
            with contextlib.redirect_stdout(io.StringIO()):
                result = model_setup.main(['--fetch', '--model-store', str(self.store)])
        self.assertEqual(result, 0)
        self.assertEqual(blob.read_bytes(), self.payload)
        self.assertEqual(list(blob.parent.glob(blob.name + '.damaged-backup*')), [])

    def test_fetch_uses_exact_reference_then_verifies(self):
        commands = []
        def pull(command, **kwargs):
            commands.append(command)
            self.make_artifact()
            return subprocess.CompletedProcess(command, 0)
        with patch.object(model_setup, 'MODEL', self.spec), \
                patch('network_permission.ask', return_value=True), \
                patch('model_setup.shutil.which', return_value='/usr/bin/ollama'), \
                patch('model_setup.subprocess.run', side_effect=pull):
            with contextlib.redirect_stdout(io.StringIO()):
                result = model_setup.main(['--fetch', '--model-store', str(self.store)])
        self.assertEqual(result, 0)
        self.assertEqual(commands, [['ollama', 'pull', self.spec.reference]])

    def test_fetch_repairs_missing_or_damaged_blob_without_deleting_other_data(self):
        for state in ('missing', 'damaged'):
            with self.subTest(state=state):
                self.store = Path(self.tmp.name) / state / 'models'
                manifest, blob = self.make_artifact()
                original_manifest = manifest.read_bytes()
                unrelated = self.store / 'blobs' / 'unrelated-model-data'
                unrelated.write_bytes(b'keep this synthetic cache entry')
                damaged = b'X' * len(self.payload)
                if state == 'missing':
                    blob.unlink()
                else:
                    blob.write_bytes(damaged)
                commands = []

                def repair(command, **kwargs):
                    commands.append(command)
                    if blob.exists():
                        # Real Ollama treats an existing blob path as a cache hit,
                        # even when its bytes do not match the requested digest.
                        return subprocess.CompletedProcess(command, 0)
                    blob.write_bytes(self.payload)
                    return subprocess.CompletedProcess(command, 0)

                with patch.object(model_setup, 'MODEL', self.spec), \
                        patch('network_permission.ask', return_value=True), \
                        patch('model_setup.shutil.which', return_value='/usr/bin/ollama'), \
                        patch('model_setup.subprocess.run', side_effect=repair), \
                        contextlib.redirect_stdout(io.StringIO()):
                    result = model_setup.main(['--fetch', '--model-store', str(self.store)])
                self.assertEqual(result, 0)
                self.assertEqual(commands, [['ollama', 'pull', self.spec.reference]])
                self.assertEqual(blob.read_bytes(), self.payload)
                self.assertEqual(manifest.read_bytes(), original_manifest)
                self.assertEqual(unrelated.read_bytes(), b'keep this synthetic cache entry')
                backups = list(blob.parent.glob(blob.name + '.damaged-backup*'))
                if state == 'damaged':
                    self.assertEqual(len(backups), 1)
                    self.assertEqual(backups[0].read_bytes(), damaged)
                else:
                    self.assertEqual(backups, [])

    def test_failed_repair_retains_backup_and_retry_uses_a_new_one(self):
        manifest, blob = self.make_artifact()
        original_manifest = manifest.read_bytes()
        unrelated = self.store / 'blobs' / 'unrelated-model-data'
        unrelated.write_bytes(b'keep this synthetic cache entry')
        damaged = b'X' * len(self.payload)
        partial = b'partial download'
        blob.write_bytes(damaged)
        attempts = 0

        def pull(command, **kwargs):
            nonlocal attempts
            attempts += 1
            if blob.exists():
                return subprocess.CompletedProcess(command, 0)
            if attempts == 1:
                blob.write_bytes(partial)
                return subprocess.CompletedProcess(command, 1)
            blob.write_bytes(self.payload)
            return subprocess.CompletedProcess(command, 0)

        with patch.object(model_setup, 'MODEL', self.spec), \
                patch('network_permission.ask', return_value=True), \
                patch('model_setup.shutil.which', return_value='/usr/bin/ollama'), \
                patch('model_setup.subprocess.run', side_effect=pull), \
                contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            first = model_setup.main(['--fetch', '--model-store', str(self.store)])
            self.assertEqual(first, 1)
            self.assertEqual(blob.read_bytes(), partial)
            backups = list(blob.parent.glob(blob.name + '.damaged-backup*'))
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_bytes(), damaged)

            second = model_setup.main(['--fetch', '--model-store', str(self.store)])
            self.assertEqual(second, 0)

        self.assertEqual(attempts, 2)
        self.assertEqual(blob.read_bytes(), self.payload)
        backups = list(blob.parent.glob(blob.name + '.damaged-backup*'))
        self.assertEqual(len(backups), 2)
        self.assertCountEqual([backup.read_bytes() for backup in backups], [damaged, partial])
        self.assertEqual(manifest.read_bytes(), original_manifest)
        self.assertEqual(unrelated.read_bytes(), b'keep this synthetic cache entry')

    def test_cancel_keeps_damaged_blob_in_place(self):
        _, blob = self.make_artifact()
        damaged = b'X' * len(self.payload)
        blob.write_bytes(damaged)
        with patch.object(model_setup, 'MODEL', self.spec), \
                patch('network_permission.ask', return_value=False), \
                patch('model_setup.shutil.which', return_value='/usr/bin/ollama'), \
                patch('model_setup.subprocess.run') as pull, \
                contextlib.redirect_stdout(io.StringIO()):
            result = model_setup.main(['--fetch', '--model-store', str(self.store)])
        self.assertEqual(result, 2)
        pull.assert_not_called()
        self.assertEqual(blob.read_bytes(), damaged)
        self.assertEqual(list(blob.parent.glob(blob.name + '.damaged-backup*')), [])

    def test_fetch_never_pulls_past_manifest_or_symlink_guards(self):
        for state in ('wrong-manifest', 'symlink'):
            with self.subTest(state=state):
                self.store = Path(self.tmp.name) / state / 'models'
                manifest, blob = self.make_artifact()
                outside = Path(self.tmp.name) / (state + '-outside.gguf')
                if state == 'wrong-manifest':
                    data = json.loads(manifest.read_text())
                    data['layers'][1]['digest'] = 'sha256:' + '0' * 64
                    manifest.write_text(json.dumps(data))
                else:
                    blob.rename(outside)
                    outside.write_bytes(b'private synthetic sentinel')
                    blob.symlink_to(outside)
                with patch.object(model_setup, 'MODEL', self.spec), \
                        patch('network_permission.ask', return_value=True) as ask, \
                        patch('model_setup.subprocess.run') as pull, \
                        contextlib.redirect_stdout(io.StringIO()), \
                        contextlib.redirect_stderr(io.StringIO()):
                    result = model_setup.main(['--fetch', '--model-store', str(self.store)])
                self.assertEqual(result, 1)
                ask.assert_not_called()
                pull.assert_not_called()
                if state == 'symlink':
                    self.assertTrue(blob.is_symlink())
                    self.assertEqual(outside.read_bytes(), b'private synthetic sentinel')

    def test_cancel_happens_before_ollama_pull(self):
        with patch('network_permission.ask', return_value=False), \
                patch('model_setup.shutil.which', return_value='/usr/bin/ollama'), \
                patch('model_setup.subprocess.run') as run:
            with contextlib.redirect_stdout(io.StringIO()):
                result = model_setup.main(['--fetch', '--model-store', str(self.store)])
        self.assertEqual(result, 2)
        run.assert_not_called()
        self.assertFalse(self.store.exists())


class RuntimeProbe(unittest.TestCase):
    def serve(self, response):
        requests = []
        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(handler):
                length = int(handler.headers.get('Content-Length', '0'))
                requests.append((handler.path, json.loads(handler.rfile.read(length))))
                body = json.dumps(response).encode()
                handler.send_response(200)
                handler.send_header('Content-Type', 'application/json')
                handler.send_header('Content-Length', str(len(body)))
                handler.end_headers()
                handler.wfile.write(body)
            def log_message(self, *args):
                pass
        server = http.server.HTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        return server, requests

    def test_bounded_generation_uses_bot_api_and_exact_model(self):
        server, requests = self.serve({'message': {'content': 'OFFLINE MODEL READY'},
                                       'done_reason': 'stop', 'prompt_eval_count': 20, 'eval_count': 4})
        url = f'http://127.0.0.1:{server.server_port}'
        result = model_setup.runtime_probe(url, timeout=5)
        self.assertTrue(result['runtime_compatible'])
        self.assertFalse(result['used_for_embeddings'])
        self.assertEqual(result['task'], 'text-generation')
        path, body = requests[0]
        self.assertEqual(path, '/api/chat')
        self.assertEqual(body['model'], model_setup.MODEL.reference)
        self.assertFalse(body['stream'])
        self.assertFalse(body['think'])
        self.assertEqual(body['options']['num_gpu'], 0)
        self.assertLessEqual(body['options']['num_predict'], 16)
        self.assertNotIn('input', body, 'This is a generation request, not an embeddings request')

    def test_empty_generation_and_remote_endpoints_fail_closed(self):
        server, _ = self.serve({'message': {'content': ''}})
        with self.assertRaisesRegex(ValueError, 'no generated content'):
            model_setup.runtime_probe(f'http://127.0.0.1:{server.server_port}', timeout=5)
        for url in ('https://example.com', 'http://localhost:11434', 'http://127.0.0.1:11434/other'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                model_setup.runtime_probe(url)

    def test_loopback_port_boundaries_are_validated(self):
        for url in ('http://127.0.0.1', 'http://127.0.0.1:1', 'http://127.0.0.1:65535'):
            with self.subTest(url=url):
                target, _ = model_setup.endpoint(url)
                self.assertTrue(target.endswith('/api/chat'))
        for url in ('http://127.0.0.1:0', 'http://127.0.0.1:65536',
                    'http://127.0.0.1:-1', 'http://127.0.0.1:not-a-port',
                    'http://127.0.0.1:'):
            with self.subTest(url=url), self.assertRaisesRegex(ValueError, 'port'):
                model_setup.endpoint(url)


if __name__ == '__main__':
    unittest.main()
