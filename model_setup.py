#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Install and verify the pinned AtomicChat LFM3 GGUF for local generation.

Ollama performs the Hugging Face transfer. This module independently checks the
resulting model blob against the reviewed upstream size and SHA-256 before any
optional localhost-only generation probe. It never uses the model for embeddings.
"""
import argparse
from dataclasses import dataclass
import hashlib
import http.client
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request


@dataclass(frozen=True)
class ModelSpec:
    repository: str
    revision: str
    filename: str
    quantization: str
    size_bytes: int
    sha256: str
    manifest: str

    @property
    def reference(self):
        return 'hf.co/' + self.repository + ':' + self.filename

    @property
    def source_url(self):
        return ('https://huggingface.co/' + self.repository + '/resolve/' +
                self.revision + '/' + self.filename)


MODEL = ModelSpec(
    repository='AtomicChat/LFM3-1.7B-Uncensored-GGUF',
    revision='3ad712542eb9de349dbd28f2739b69c925cdec7d',
    filename='LFM3-1.7B-Uncensored-AD-Q4_K_M.gguf',
    quantization='AD-Q4_K_M',
    size_bytes=1132208000,
    sha256='b22df65673b54ed326f18f74826d76f3b65dadc237ffd6306cd52be04544827d',
    manifest=('manifests/hf.co/AtomicChat/LFM3-1.7B-Uncensored-GGUF/'
              'LFM3-1.7B-Uncensored-AD-Q4_K_M.gguf'),
)
MANIFEST_CAP = 65536
RESPONSE_CAP = 65536
MODEL_LAYER = 'application/vnd.ollama.image.model'


class RepairableArtifactError(ValueError):
    """The pinned manifest is valid, but its regular GGUF blob needs repair."""

    def __init__(self, message, blob=None):
        super().__init__(message)
        self.blob = blob


def plan(spec=MODEL):
    """Return public, secret-free provenance; this performs no I/O."""
    return {
        'repository': spec.repository,
        'revision': spec.revision,
        'source_url': spec.source_url,
        'reference': spec.reference,
        'filename': spec.filename,
        'quantization': spec.quantization,
        'size_bytes': spec.size_bytes,
        'sha256': spec.sha256,
        'task': 'text-generation',
        'used_for_embeddings': False,
        'runtime': 'Ollama with LFM3 support',
        'license': 'LFM Open License v1.0; review commercial-use and redistribution terms',
        'notice': 'Safety-ablated weights; generated text is untrusted and is not search evidence.',
    }


def open_regular(path):
    """Open a leaf without following links or blocking on special files."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError('Model store entry is not a regular file')
        return fd, info
    except BaseException:
        os.close(fd)
        raise


def read_manifest(store, spec):
    path = store / PurePosixPath(spec.manifest)
    fd, info = open_regular(path)
    with os.fdopen(fd, 'rb') as stream:
        if info.st_size > MANIFEST_CAP:
            raise ValueError('Ollama model manifest exceeds the safe size limit')
        raw = stream.read(MANIFEST_CAP + 1)
    if len(raw) > MANIFEST_CAP:
        raise ValueError('Ollama model manifest exceeds the safe size limit')
    manifest = json.loads(raw)
    if not isinstance(manifest, dict) or not isinstance(manifest.get('layers'), list):
        raise ValueError('Invalid Ollama model manifest')
    return manifest


def verify_artifact(store, spec=MODEL):
    """Verify both Ollama's manifest and the complete cached GGUF byte stream."""
    store = Path(os.path.abspath(store))
    manifest = read_manifest(store, spec)
    layers = [layer for layer in manifest['layers']
              if isinstance(layer, dict) and layer.get('mediaType') == MODEL_LAYER]
    if len(layers) != 1:
        raise ValueError('Expected exactly one GGUF model layer in the Ollama manifest')
    layer = layers[0]
    if layer.get('digest') != 'sha256:' + spec.sha256 or layer.get('size') != spec.size_bytes:
        raise ValueError('Ollama model layer does not match the pinned AtomicChat artifact')
    candidates = [store / 'blobs' / ('sha256-' + spec.sha256),
                  store / 'blobs' / 'sha256' / spec.sha256]
    present = []
    for candidate in candidates:
        try:
            os.lstat(candidate)
        except FileNotFoundError:
            continue
        present.append(candidate)
    if not present:
        raise RepairableArtifactError('Pinned Ollama GGUF blob is missing')
    if len(present) != 1:
        raise ValueError('Expected one unambiguous Ollama GGUF blob')
    fd, info = open_regular(present[0])
    with os.fdopen(fd, 'rb') as stream:
        if info.st_size != spec.size_bytes:
            raise RepairableArtifactError('Cached GGUF size differs from the pinned artifact', present[0])
        digest = hashlib.sha256()
        total = 0
        while True:
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > spec.size_bytes:
                raise ValueError('Cached GGUF exceeds the pinned artifact size')
            digest.update(chunk)
    if total != spec.size_bytes or digest.hexdigest() != spec.sha256:
        raise RepairableArtifactError('Cached GGUF checksum differs from the pinned artifact', present[0])
    return {'verified': True, 'size_bytes': total, 'sha256': digest.hexdigest(),
            'manifest': spec.manifest, 'task': 'text-generation', 'used_for_embeddings': False}


def preserve_damaged_blob(blob):
    """Move a known damaged regular blob aside without overwriting any backup."""
    blob = Path(blob)
    fd, info = open_regular(blob)
    try:
        index = 0
        while True:
            suffix = '.damaged-backup' + (f'-{index}' if index else '')
            backup = blob.with_name(blob.name + suffix)
            try:
                os.link(blob, backup, follow_symlinks=False)
            except FileExistsError:
                index += 1
                continue
            try:
                current = os.lstat(blob)
                preserved = os.lstat(backup)
                identity = (info.st_dev, info.st_ino)
                if ((current.st_dev, current.st_ino) != identity or
                        (preserved.st_dev, preserved.st_ino) != identity or
                        not stat.S_ISREG(preserved.st_mode)):
                    raise ValueError('Pinned GGUF blob changed before it could be preserved')
                os.unlink(blob)
            except BaseException:
                os.unlink(backup)
                raise
            return backup
    finally:
        os.close(fd)


def endpoint(url):
    parsed = urllib.parse.urlsplit(url)
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError('Ollama loopback port must be an integer from 1 to 65535') from exc
    if (parsed.scheme != 'http' or parsed.hostname != '127.0.0.1' or
            parsed.username or parsed.password or parsed.query or parsed.fragment or
            parsed.path not in ('', '/')):
        raise ValueError('Ollama must use numeric HTTP loopback without a path')
    if ((port is not None and not 1 <= port <= 65535) or
            (port is None and parsed.netloc.endswith(':'))):
        raise ValueError('Ollama loopback port must be from 1 to 65535')
    return urllib.parse.urlunsplit(('http', parsed.netloc, '/api/chat', '', '')), parsed.netloc


def runtime_probe(url='http://127.0.0.1:11434', threads=4, timeout=120, spec=MODEL):
    """Exercise generation through the same Ollama /api/chat shape used by the bot."""
    target, _ = endpoint(url)
    request_body = {
        'model': spec.reference,
        'messages': [
            {'role': 'system', 'content': 'This is a bounded local runtime compatibility check.'},
            {'role': 'user', 'content': 'Reply with exactly: OFFLINE MODEL READY'},
        ],
        'stream': False,
        'think': False,
        'keep_alive': 0,
        'options': {
            'num_ctx': 2048, 'num_gpu': 0, 'num_batch': 128, 'num_thread': threads,
            'num_predict': 16, 'temperature': 0, 'top_k': 1, 'top_p': 1, 'seed': 42,
        },
    }

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args):
            raise ValueError('Redirect forbidden')

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    request = urllib.request.Request(target, json.dumps(request_body).encode(),
                                     {'Content-Type': 'application/json'})
    with opener.open(request, timeout=timeout) as response:
        raw = response.read(RESPONSE_CAP + 1)
    if len(raw) > RESPONSE_CAP:
        raise ValueError('Ollama compatibility response exceeds the safe size limit')
    result = json.loads(raw)
    content = result.get('message', {}).get('content')
    if not isinstance(content, str) or not content.strip():
        raise ValueError('Ollama returned no generated content; LFM3 compatibility is unverified')
    return {
        'runtime_compatible': True,
        'endpoint': target,
        'task': 'text-generation',
        'used_for_embeddings': False,
        'response_chars': len(content),
        'done_reason': result.get('done_reason'),
        'input_tokens': result.get('prompt_eval_count'),
        'output_tokens': result.get('eval_count'),
    }


def preflight_space(store, spec=MODEL):
    probe = Path(os.path.abspath(store))
    while not probe.exists():
        if probe.parent == probe:
            raise ValueError('Model store has no existing filesystem ancestor')
        probe = probe.parent
    required = spec.size_bytes + 256 * 1024 * 1024
    free = shutil.disk_usage(probe).free
    if free < required:
        raise ValueError('Insufficient model-store space; need the pinned GGUF plus 256 MiB safety margin')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true',
                        help='Fetch the exact full filename through Ollama, then verify every GGUF byte')
    parser.add_argument('--test', action='store_true',
                        help='Verify the local artifact and run a bounded CPU generation probe; no Internet')
    parser.add_argument('--model-store', type=Path,
                        default=Path(os.environ.get('OLLAMA_MODELS', Path.home() / '.ollama/models')),
                        help='Ollama model store used by the selected server')
    parser.add_argument('--ollama-url', default='http://127.0.0.1:11434',
                        help='Numeric loopback Ollama base URL (default: %(default)s)')
    parser.add_argument('--threads', type=int, default=4)
    args = parser.parse_args(argv)
    print(json.dumps(plan(MODEL), indent=2))
    if not args.fetch and not args.test:
        print('DRY RUN: no network, model-store writes, service changes or generation.')
        return 0
    if not 1 <= args.threads <= 64:
        parser.error('--threads must be between 1 and 64')
    try:
        target, host = endpoint(args.ollama_url)
        verified = None
        damaged_blob = None
        if args.fetch:
            try:
                verified = verify_artifact(args.model_store, MODEL)
            except (FileNotFoundError, RepairableArtifactError) as exc:
                if isinstance(exc, RepairableArtifactError):
                    damaged_blob = exc.blob
                    print('The pinned manifest is present, but its GGUF blob is missing or damaged. '
                          'Asking Ollama to repair that exact artifact without deleting other model-store data.')
            if verified is not None:
                print('Pinned artifact already verified; no network request needed.')
            else:
                preflight_space(args.model_store, MODEL)
                if not shutil.which('ollama'):
                    raise ValueError('Ollama is not installed; install it separately with LFM3 support')
                sys.path.insert(0, str(Path(__file__).resolve().parent))
                from network_permission import ask
                if not ask('fetch the displayed 1.13 GB safety-ablated AtomicChat LFM3 GGUF from Hugging Face through Ollama. Review its LFM Open License v1.0 before use.'):
                    print('Model download cancelled; no model-store write was requested.')
                    return 2
                if damaged_blob is not None:
                    backup = preserve_damaged_blob(damaged_blob)
                    print(f'Preserved the damaged pinned blob at {backup} before requesting the pull.')
                env = dict(os.environ, OLLAMA_HOST=host)
                result = subprocess.run(['ollama', 'pull', MODEL.reference], env=env, check=False)
                if result.returncode:
                    raise ValueError('Ollama could not fetch the exact Hugging Face artifact; no substitute was selected')
                verified = verify_artifact(args.model_store, MODEL)
        if verified is None:
            verified = verify_artifact(args.model_store, MODEL)
        result = {'status': 'verified', 'model': plan(MODEL), 'artifact': verified}
        if args.test:
            result['runtime'] = runtime_probe(args.ollama_url, args.threads, spec=MODEL)
            result['status'] = 'ready'
        print(json.dumps(result, indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError, urllib.error.URLError,
            http.client.HTTPException, subprocess.SubprocessError) as exc:
        print('Model setup failed: ' + str(exc), file=sys.stderr)
        print('No other model was substituted. Existing model-store data was not deleted; lexical search remains available.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
