"""Shoppers always get a ready page.

The database is far from the web server, so a page that has to ask it for everything takes seconds.
A page is therefore kept after its first visit. When the copy is older than FRESH, the next visitor
still gets it at once and a new copy is made in the background. Saving something in the admin
throws all copies away. Checkout never relies on this: price_cart() reads prices from the database.
"""
import threading
import time
from functools import wraps

from flask import request

FRESH = 600           # seconds before a copy is renewed. Each renewal uses up part of the database's free monthly traffic
KEEP = 24 * 3600      # seconds before a copy nobody asked for is dropped
REFRESHING = 'bohubrihi.refreshing'


class Ready:
    def __init__(self, app, cache, key):
        self.app, self.cache, self.page_key = app, cache, key
        self.version = 0      # goes up when the admin saves, so a copy made before that is never stored
        self.busy = set()
        self.lock = threading.Lock()
        self.renewing = threading.Semaphore(1)  # renewing many pages at once used up the database's connections
        self.warm_paths = None

    def _store(self, key, value, version):
        if version == self.version:
            self.cache.set(key, (time.time(), value), timeout=KEEP)

    def _in_background(self, key, work, queue=True):
        with self.lock:
            if key in self.busy:
                return
            self.busy.add(key)

        def run():
            try:
                if queue:
                    with self.renewing:
                        work()
                else:
                    work()
            except Exception:
                self.app.logger.exception('Could not renew %s', key)
            finally:
                with self.lock:
                    self.busy.discard(key)
        threading.Thread(target=run, daemon=True).start()

    def _visit(self, path, lang, script_root=''):
        client = self.app.test_client()
        client.set_cookie('bbLang', lang)
        return client.get(script_root + path, environ_overrides={REFRESHING: True})

    def data(self, key, make):
        """The result of make(), which must not depend on the visitor."""
        hit = self.cache.get(key)

        def renew():
            version = self.version
            value = make()
            self._store(key, value, version)
            return value

        if hit is None:
            return renew()
        if time.time() - hit[0] > FRESH:
            def later():
                with self.app.test_request_context('/'):  # picture addresses need a request
                    renew()
            self._in_background(key, later)
        return hit[1]

    def page(self, *params, unless=None):
        """Keep a page, one copy per language and per listed URL parameter."""
        def wrap(view):
            @wraps(view)
            def shown(**kwargs):
                if (unless and unless()) or request.args.get('q'):
                    return view(**kwargs)
                key, lang = self.page_key(params)
                hit = None if request.environ.get(REFRESHING) else self.cache.get(key)
                if hit is None:
                    version = self.version
                    body = view(**kwargs)
                    if isinstance(body, str):
                        self._store(key, body, version)
                    return body
                if time.time() - hit[0] > FRESH:
                    path, root = request.full_path, request.script_root
                    self._in_background(key, lambda: self._visit(path, lang, root))
                return hit[1]
            return shown
        return wrap

    def clear(self):
        self.version += 1
        self.cache.clear()
        self.warm()

    def warm(self):
        """Visit the main pages once, slowly, so that the first customer doesn't have to wait either."""
        if not self.warm_paths:
            return
        version = self.version

        def run():
            time.sleep(5)
            with self.app.app_context():
                paths = self.warm_paths()
            for path in paths:
                for lang in ('bn', 'en'):
                    if version != self.version:
                        return
                    self._visit(path, lang)
                    time.sleep(.3)
        self._in_background(f'warm {version}', run, queue=False)
